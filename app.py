"""CampusFlow student operations dashboard."""

from __future__ import annotations

import sqlite3
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

from academic_ui import render_academic_setup, render_enrollments_and_results
from authentication import hash_password, validate_account, verify_password
from database import (
    academic_performance_distribution, academic_schema_ready, add_student, add_students_if_missing, attendance_trend,
    department_distribution, delete_student, enrollment_trend, fee_trend,
    get_database_path, get_operational_stats, get_student, initialize_database, list_attendance,
    list_academic_departments, list_departments, list_students, recent_activities, recent_payments, student_fee_balances,
    create_first_admin, create_user, get_user_by_id, get_user_for_auth, list_users,
    record_attendance, record_attendance_batch, record_fee_payment, set_user_active, set_user_role, update_student,
    top_performing_students, update_user_password, user_count,
)
from exports import students_csv, students_excel, students_pdf
from presentation import student_table_html
from validation import validate_student


DEMO_STUDENTS = [
    {"student_id": "STU-1001", "name": "Aarav Mehta", "email": "aarav.mehta@example.edu", "department": "Computer Science", "marks": 92.5},
    {"student_id": "STU-1002", "name": "Maya Patel", "email": "maya.patel@example.edu", "department": "Business", "marks": 86.0},
    {"student_id": "STU-1003", "name": "Noah Williams", "email": "noah.williams@example.edu", "department": "Mathematics", "marks": 78.5},
    {"student_id": "STU-1004", "name": "Isha Rao", "email": "isha.rao@example.edu", "department": "Computer Science", "marks": 95.0},
    {"student_id": "STU-1005", "name": "Liam Chen", "email": "liam.chen@example.edu", "department": "Biology", "marks": 81.0},
]


st.set_page_config(page_title="CampusFlow | Student operations", page_icon=":material/school:", layout="wide")
initialize_database()

st.markdown("""
<style>
:root { --navy:#102a43; --navy-2:#183b56; --blue:#356ae6; --teal:#18a999; --ink:#172b4d; --muted:#718096; --line:#e6edf4; }
.stApp { background:#f4f7fb; color:var(--ink); }
.block-container { max-width:1500px; padding-top:1.4rem; padding-bottom:2.5rem; }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#102a43 0%,#173b59 100%); }
[data-testid="stSidebar"] * { color:#e8f0f7; }
[data-testid="stSidebar"] input, [data-testid="stSidebar"] [data-baseweb="select"] > div { background:#173b59; }
.brand-mark { display:flex; align-items:center; gap:.7rem; color:#fff; font-weight:800; font-size:1.12rem; letter-spacing:-.02em; margin:.25rem 0 1.2rem; }
.brand-icon { display:grid; place-items:center; width:38px; height:38px; border-radius:12px; background:linear-gradient(135deg,#4679ff,#18a999); font-size:1.1rem; }
.side-note { color:#a9bdd0; font-size:.78rem; line-height:1.5; }
.eyebrow { color:#356ae6; letter-spacing:.12em; text-transform:uppercase; font-size:.7rem; font-weight:800; }
.hero-title { font-size:2rem; font-weight:800; letter-spacing:-.045em; color:#102a43; margin:.15rem 0; }
.hero-copy { color:#718096; margin:0 0 .6rem; }
[data-testid="stMetric"] { background:#fff; border:1px solid #e6edf4; border-radius:16px; padding:1rem 1.1rem; box-shadow:0 5px 20px rgba(18,42,67,.035); transition:transform .18s ease, box-shadow .18s ease; }
[data-testid="stMetric"]:hover { transform:translateY(-2px); box-shadow:0 10px 26px rgba(18,42,67,.09); }
[data-testid="stMetricLabel"] { color:#718096; font-weight:600; }
[data-testid="stMetricValue"] { color:#102a43; font-weight:800; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius:16px; border-color:#e6edf4; background:#fff; box-shadow:0 5px 20px rgba(18,42,67,.025); }
div[data-testid="stForm"] { border:1px solid #e6edf4; border-radius:14px; padding:1rem; }
div.stButton > button, div[data-testid="stFormSubmitButton"] > button, [data-testid="stDownloadButton"] button { border-radius:10px; font-weight:700; transition:transform .15s ease, box-shadow .15s ease; }
div.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover { transform:translateY(-1px); box-shadow:0 5px 14px rgba(53,106,230,.18); }
.student-table-wrap { overflow-x:auto; background:#fff; border:1px solid #e6edf4; border-radius:14px; box-shadow:0 5px 20px rgba(18,42,67,.025); }
.student-table { width:100%; border-collapse:collapse; font-size:.88rem; }
.student-table th { background:#f7f9fc; color:#62748a; font-size:.72rem; font-weight:800; letter-spacing:.06em; text-align:left; text-transform:uppercase; }
.student-table th, .student-table td { padding:.82rem .95rem; border-bottom:1px solid #edf1f6; white-space:nowrap; }
.student-table tbody tr:hover { background:#f7fbff; }
.student-table tbody tr:last-child td { border-bottom:0; }
@media (max-width:640px) { .hero-title {font-size:1.55rem;} .block-container {padding-left:1rem;padding-right:1rem;} .student-table th,.student-table td {padding:.65rem .7rem;} }
</style>
""", unsafe_allow_html=True)


def render_account_gate() -> dict | None:
    """Bootstrap the first administrator, then authenticate every workspace session."""
    account = st.session_state.get("authenticated_user")
    if account:
        current = get_user_by_id(account["user_id"])
        if current and current["is_active"] and current["auth_version"] == account["auth_version"]:
            st.session_state.authenticated_user = current
            return current
        st.session_state.pop("authenticated_user", None)

    st.markdown('<div class="brand-mark"><span class="brand-icon">CF</span>CampusFlow</div>', unsafe_allow_html=True)
    if user_count() == 0:
        st.title("Set up your workspace administrator", icon=":material/admin_panel_settings:")
        st.caption("Create the first local administrator account. This setup screen is removed after the first account is created.")
        with st.form("initial_admin_form"):
            name = st.text_input("Full name")
            email = st.text_input("Work email")
            password = st.text_input("Password", type="password", help="Use at least 12 characters.")
            confirm = st.text_input("Confirm password", type="password")
            submitted = st.form_submit_button("Create administrator", type="primary")
        if submitted:
            error = validate_account(name, email, password)
            if error:
                st.error(error)
            elif password != confirm:
                st.error("The passwords do not match.")
            else:
                try:
                    user_id = create_first_admin(name, email, hash_password(password))
                    st.session_state.authenticated_user = get_user_by_id(user_id)
                    st.rerun()
                except (ValueError, sqlite3.IntegrityError) as error:
                    st.error(str(error))
        return None

    st.title("Sign in to CampusFlow", icon=":material/lock:")
    st.caption("Use your workspace account to continue.")
    with st.form("login_form"):
        email = st.text_input("Email address")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        user = get_user_for_auth(email)
        if user and user["is_active"] and verify_password(password, user["password_hash"]):
            st.session_state.authenticated_user = get_user_by_id(user["user_id"])
            st.rerun()
        st.error("The email or password is incorrect, or the account is inactive.")
    return None


current_user = render_account_gate()
if current_user is None:
    st.stop()


PAGES = [
    "Overview", "Student Management", "Attendance Management", "Fee Management",
    "Academics and Grades", "Academic Setup", "Enrollments & Results",
    "Reports and Analytics", "User Management", "Settings",
]
PAGE_ICONS = [":material/dashboard:", ":material/groups:", ":material/event_available:", ":material/payments:",
              ":material/school:", ":material/account_tree:", ":material/assignment:",
              ":material/analytics:", ":material/manage_accounts:", ":material/settings:"]
ROLE_PAGES = {
    "Admin": PAGES,
    "Staff": [page_name for page_name in PAGES if page_name != "User Management"],
    "Viewer": ["Overview", "Student Management", "Academics and Grades", "Academic Setup",
               "Enrollments & Results", "Reports and Analytics", "Settings"],
}
allowed_pages = ROLE_PAGES[current_user["role"]]
can_write = current_user["role"] in {"Admin", "Staff"}

with st.sidebar:
    st.markdown('<div class="brand-mark"><span class="brand-icon">CF</span>CampusFlow</div>', unsafe_allow_html=True)
    st.caption("STUDENT OPERATIONS")
    st.caption(f"{current_user['name']} · {current_user['role']}")
    page = st.radio(
        "Navigation", allowed_pages,
        format_func=lambda item: f"{PAGE_ICONS[PAGES.index(item)]}  {item}",
        label_visibility="collapsed", key="page_navigation",
    )
    st.markdown("---")
    sidebar_stats = get_operational_stats()
    st.markdown(f"**{sidebar_stats['total_students']:,}** students in your workspace")
    st.markdown('<p class="side-note">Your records stay in the local SQLite database.</p>', unsafe_allow_html=True)
    if st.button("Sign out", icon=":material/logout:", width="stretch"):
        st.session_state.pop("authenticated_user", None)
        st.rerun()


def page_heading(title: str, subtitle: str, icon: str) -> None:
    st.markdown(f'<div class="eyebrow">CampusFlow / {escape(title)}</div>', unsafe_allow_html=True)
    st.title(title, icon=icon, anchor=False)
    st.caption(subtitle)


def draw_chart(title: str, subtitle: str, labels: list[str], values: list[int | float], *, color: str = "#356ae6", chart_type: str = "line", value_label: str = "Students", suffix: str = "") -> None:
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.caption(subtitle)
        if not labels:
            st.info("No records are available for this chart yet.")
            return
        series: dict[str, object] = {"type": chart_type, "name": value_label, "data": values}
        if chart_type == "line":
            series.update(smooth=True, showSymbol=True, areaStyle={"opacity": .12})
        if chart_type == "bar":
            series.pop("smooth", None)
            series.pop("showSymbol", None)
            series.pop("areaStyle", None)
            series["itemStyle"] = {"color": color, "borderRadius": [6, 6, 0, 0]}
        st.echarts_chart({
            "tooltip": {"trigger": "axis"}, "grid": {"left": 8, "right": 18, "top": 20, "bottom": 28, "containLabel": True},
            "xAxis": {"type": "category", "data": labels, "boundaryGap": chart_type == "bar", "axisLine": {"lineStyle": {"color": "#dbe4ee"}}, "axisLabel": {"color": "#718096"}},
            "yAxis": {"type": "value", "axisLabel": {"color": "#718096", "formatter": f"{{value}}{suffix}"}, "splitLine": {"lineStyle": {"color": "#edf1f6"}}},
            "series": [series],
            "color": [color],
        }, height=260, alt=f"{title}: {subtitle}")


def render_student_form(existing: dict | None = None) -> None:
    editing = existing is not None
    with st.form("edit_student_form" if editing else "add_student_form", clear_on_submit=not editing):
        first, second, third = st.columns(3)
        student_id = first.text_input("Student ID", value=existing["student_id"] if editing else "", disabled=editing, placeholder="e.g. STU-2026-014")
        name = second.text_input("Full name", value=existing["name"] if editing else "")
        email = third.text_input("Email address", value=existing["email"] if editing else "")
        fourth, fifth, sixth = st.columns(3)
        if academic_schema_ready():
            departments = list_academic_departments()
            existing_department = existing["department"] if editing else None
            department_options = [
                item["name"] for item in departments
                if item["is_active"] or item["name"] == existing_department
            ]
            if department_options:
                selected_index = department_options.index(existing_department) if existing_department in department_options else 0
                department = fourth.selectbox(
                    "Department", department_options, index=selected_index,
                    key=f"student_department_{existing['student_id']}" if editing else "new_student_department",
                )
            else:
                fourth.text_input("Department", value="Add a department in Academic Setup first", disabled=True)
                department = ""
        else:
            department = fourth.text_input("Department", value=existing["department"] if editing else "")
        marks = fifth.number_input("Marks", min_value=0.0, max_value=100.0, value=float(existing["marks"]) if editing else 0.0, step=0.5)
        fee_due = sixth.number_input("Fee due", min_value=0.0, value=float(existing.get("fee_due", 0)) if editing else 0.0, step=100.0)
        status_options = ["Active", "Inactive"]
        student_status = st.selectbox("Student status", status_options, index=status_options.index(existing.get("status", "Active")) if editing else 0)
        submitted = st.form_submit_button("Save changes" if editing else "Add student", type="primary", width="stretch")
    if submitted:
        student, error = validate_student(student_id, name, email, department, marks)
        if error:
            st.error(error)
            return
        student.update(status=student_status, fee_due=fee_due)
        try:
            if editing:
                update_student(existing["student_id"], student)
                st.success("Student details updated.")
            else:
                add_student(student)
                st.success(f"{student['name']} was added.")
            st.rerun()
        except ValueError as error:
            st.error(str(error))
        except sqlite3.IntegrityError:
            st.error("That student ID or email address is already in use.")
        except (sqlite3.Error, OSError) as error:
            st.error(f"The student record could not be saved: {error}")


stats = get_operational_stats()

if page == "Overview":
    page_heading("Overview", "A live view of student activity, academic progress, attendance, and fees.", ":material/space_dashboard:")
    with st.container(horizontal=True):
        st.metric("Total students", f"{stats['total_students']:,}", border=True, help="All student profiles in the database")
        st.metric("Active students", f"{stats['active_students']:,}", border=True)
        st.metric("Inactive students", f"{stats['inactive_students']:,}", border=True)
    with st.container(horizontal=True):
        st.metric("Total fee demand", f"{stats['total_fees_due']:,.0f}", border=True, help="Sum of fee obligations recorded on student profiles")
        st.metric("Fees collected", f"{stats['total_fees_paid']:,.0f}", border=True, help="Sum of recorded payment transactions")
        st.metric("Outstanding fees", f"{stats['outstanding_fees']:,.0f}", border=True, help="Unpaid balances, floored at zero for each student")
        st.metric("Fee collection", f"{stats['fee_collection_percentage']:.1f}%" if stats["fee_collection_percentage"] is not None else "Not recorded", border=True, help="Recorded payments divided by student fee obligations")
    with st.container(horizontal=True):
        st.metric("Average attendance", f"{stats['attendance_percentage']:.1f}%" if stats["attendance_percentage"] is not None else "Not recorded", border=True, help="Present attendance records divided by all recorded attendance")
        st.metric("Pass percentage", f"{stats['pass_percentage']:.1f}%" if stats["pass_percentage"] is not None else "Not recorded", border=True, help="Students with current recorded marks of 50/100 or higher")
        st.metric("Students at risk", f"{stats['students_at_risk']:,}", border=True, help="Students with attendance below 75% among their recorded attendance")
    trend = enrollment_trend()
    attendance = attendance_trend()
    fees = fee_trend()
    departments = department_distribution()
    performance = academic_performance_distribution()
    performers = top_performing_students(10)
    left, right = st.columns([1.5, 1], gap="medium")
    with left:
        draw_chart("Enrollment trends", "Student registrations by month", [row["month"] for row in trend], [row["total"] for row in trend], color="#356ae6", chart_type="line", value_label="Registrations")
    with right:
        draw_chart("Attendance analytics", "Monthly attendance rate", [row["month"] for row in attendance], [row["percentage"] for row in attendance], color="#18a999", chart_type="bar", value_label="Attendance", suffix="%")
    left, right = st.columns([1, 1], gap="medium")
    with left:
        draw_chart("Fee collection analytics", "Recorded payments by month", [row["month"] for row in fees], [row["amount"] for row in fees], color="#18a999", chart_type="bar", value_label="Collected")
    with right:
        with st.container(border=True):
            st.markdown("**Recent registrations**")
            st.caption("Latest student profiles from the database")
            recent = sorted(list_students(), key=lambda row: row.get("created_at", ""), reverse=True)[:5]
            if recent:
                for student in recent:
                    st.markdown(f"**{escape(student['name'])}** · {escape(student['department'])}")
                    st.caption(f"{escape(student['student_id'])} · {escape(student.get('created_at', '')[:10])}")
            else:
                st.caption("No student registrations yet.")
    left, right = st.columns([1, 1], gap="medium")
    with left:
        draw_chart("Students by department", "Current student profile counts", [row["department"] for row in departments], [row["total"] for row in departments], color="#775dd0", chart_type="bar", value_label="Students")
    with right:
        draw_chart("Academic performance distribution", "Current overall marks grouped into score bands (pass threshold: 50/100)", [row["band"] for row in performance] if stats["total_students"] else [], [row["total"] for row in performance] if stats["total_students"] else [], color="#e58e26", chart_type="bar", value_label="Students")
    with st.container(border=True):
        st.markdown("**Top performing students**")
        st.caption("Ranked by the current marks value stored on each student profile")
        if performers:
            st.dataframe(
                performers,
                hide_index=True,
                width="stretch",
                alt="Top performing students ranked by their currently recorded marks",
                column_config={"marks": st.column_config.NumberColumn("Marks", format="%.1f")},
            )
        else:
            st.caption("No student marks are available yet.")
    with st.container(border=True):
        st.markdown("**Recent activity**")
        activities = recent_activities()
        if activities:
            for item in activities:
                cols = st.columns([2, 5, 2])
                cols[0].markdown(f"**{escape(item['event'])}**")
                cols[1].write(item["details"])
                cols[2].caption(item["created_at"])
        else:
            st.caption("Activity will appear here as records are added and updated.")

elif page == "Student Management":
    page_heading(page, "Search, filter, and maintain your student directory.", ":material/groups:")
    if can_write and st.button("Load demo records", icon=":material/library_add:", help="Add sample records without replacing existing data"):
        try:
            added = add_students_if_missing(DEMO_STUDENTS)
            st.success(f"Added {added} demo record{'s' if added != 1 else ''}. Existing records were kept.")
            st.rerun()
        except sqlite3.Error as error:
            st.error(f"Demo records could not be added: {error}")
    with st.container(border=True):
        search_col, department_col, status_col = st.columns([2, 1, 1])
        search = search_col.text_input("Search students", placeholder="Name, ID, email, or department")
        department = department_col.selectbox("Department", ["All departments", *list_departments()])
        status = status_col.selectbox("Status", ["All statuses", "Active", "Inactive"])
    records = list_students(search=search, department=department, status=status)
    st.caption(f"Showing {len(records)} of {stats['total_students']} student records")
    if records:
        st.markdown(student_table_html(records), unsafe_allow_html=True)
        if can_write:
            edit_col, delete_col = st.columns([3, 1])
            chosen = edit_col.selectbox("Select a student to edit or remove", [row["student_id"] for row in records], format_func=lambda student_key: next(f"{r['name']} · {r['student_id']}" for r in records if r["student_id"] == student_key))
            selected = get_student(chosen)
            with st.expander("Edit student", icon=":material/edit:"):
                render_student_form(selected)
            if delete_col.button("Delete selected student", type="secondary", icon=":material/delete:"):
                try:
                    delete_student(chosen)
                    st.success("Student record deleted.")
                    st.rerun()
                except sqlite3.Error as error:
                    st.error(f"The student could not be deleted: {error}")
    else:
        st.info("No student records match these filters.")
    if can_write:
        with st.expander("Add a student", icon=":material/person_add:"):
            render_student_form()
    else:
        st.caption("Viewer access is read-only.")

elif page == "Attendance Management":
    page_heading(page, "Record daily attendance and review the current attendance register.", ":material/event_available:")
    active = list_students(status="Active")
    if not active:
        st.info("Add an active student before recording attendance.")
    else:
        register_date = st.date_input("Register date", value=date.today(), key="register_date")
        date_key = register_date.isoformat()
        register = list_attendance(date_key)
        with st.container(border=True):
            st.markdown("**Daily class register**")
            st.caption("Mark each student and save once. Unmarked students are left unchanged.")
            attendance_by_id = {row["student_id"]: row["status"] or "Unmarked" for row in register}
            with st.form("daily_attendance_form"):
                attendance_updates: dict[str, str] = {}
                for row in register:
                    name_col, id_col, status_col = st.columns([3, 1.5, 3])
                    name_col.write(row["name"])
                    id_col.caption(row["student_id"])
                    options = ["Unmarked", "Present", "Absent"]
                    current_status = attendance_by_id[row["student_id"]]
                    default_index = options.index(current_status) if current_status in options else 0
                    attendance_updates[row["student_id"]] = status_col.radio(
                        f"Attendance for {row['name']}", options, index=default_index,
                        horizontal=True, key=f"daily_attendance_{date_key}_{row['student_id']}",
                        label_visibility="collapsed",
                    )
                save_register = st.form_submit_button("Save daily register", type="primary", width="stretch")
            if save_register:
                try:
                    saved = record_attendance_batch(date_key, attendance_updates)
                    st.success(f"Saved attendance for {saved} student{'s' if saved != 1 else ''}.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    st.error(f"The daily register could not be saved: {error}")
        with st.container(border=True):
            with st.form("attendance_form"):
                student_key = st.selectbox("Student", [row["student_id"] for row in active], format_func=lambda key: next(f"{row['name']} · {key}" for row in active if row["student_id"] == key))
                attendance_date = st.date_input("Attendance date", value=register_date, key="single_attendance_date")
                attendance_status = st.radio("Attendance status", ["Present", "Absent"], horizontal=True)
                save_attendance = st.form_submit_button("Save attendance", type="primary")
            if save_attendance:
                try:
                    record_attendance(student_key, attendance_date.isoformat(), attendance_status)
                    st.success("Attendance saved.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    st.error(f"Attendance could not be saved: {error}")
        register = list_attendance(register_date.isoformat())
        st.subheader(f"Today's register · {date.today().strftime('%b %d, %Y')}")
        if register:
            for row in register:
                cols = st.columns([4, 2, 2])
                cols[0].write(f"{row['name']} · {row['department']}")
                cols[1].write(row["student_id"])
                if row["status"]:
                    cols[2].badge(row["status"], color="green" if row["status"] == "Present" else "red")
                else:
                    cols[2].badge("Unmarked", color="gray")

elif page == "Fee Management":
    page_heading(page, "Track student fee obligations and record payments.", ":material/payments:")
    due, paid = st.columns(2)
    due.metric("Fees due", f"{stats['total_fees_due']:,.2f}", border=True)
    paid.metric("Fees collected", f"{stats['total_fees_paid']:,.2f}", border=True)
    fee_students = student_fee_balances()
    if fee_students:
        with st.container(border=True):
            st.markdown("**Record a payment**")
            with st.form("fee_payment_form"):
                student_key = st.selectbox("Student", [row["student_id"] for row in fee_students], format_func=lambda key: next(f"{row['name']} · balance {row['balance']:,.2f}" for row in fee_students if row["student_id"] == key))
                amount = st.number_input("Payment amount", min_value=0.01, step=100.0)
                note = st.text_input("Payment reference", max_chars=120)
                submitted = st.form_submit_button("Record payment", type="primary")
            if submitted:
                try:
                    record_fee_payment(student_key, amount, note)
                    st.success("Payment recorded.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    st.error(f"Payment could not be recorded: {error}")
    st.subheader("Recent payments")
    payments = recent_payments()
    if payments:
        for payment in payments:
            cols = st.columns([3, 2, 2, 3])
            cols[0].write(payment["name"])
            cols[1].write(payment["student_id"])
            cols[2].write(f"{payment['amount']:,.2f}")
            cols[3].caption(f"{payment['paid_at']} · {payment['note']}")
    else:
        st.caption("No payments have been recorded yet.")
    st.subheader("Student fee balances")
    for fee_student in fee_students:
        cols = st.columns([3, 2, 2, 2])
        cols[0].write(fee_student["name"])
        cols[1].write(fee_student["student_id"])
        cols[2].caption(f"Due {fee_student['amount_due']:,.2f} · paid {fee_student['amount_paid']:,.2f}")
        cols[3].write(f"Balance {fee_student['balance']:,.2f}")

elif page == "Academics and Grades":
    page_heading(page, "Review academic outcomes using recorded student marks.", ":material/school:")
    average, students_count, departments_count = st.columns(3)
    average.metric("Average marks", f"{stats['average_marks']:.1f} / 100", border=True)
    students_count.metric("Students assessed", f"{stats['total_students']:,}", border=True)
    departments_count.metric("Departments", f"{len(list_departments()):,}", border=True)
    by_dept: dict[str, list[float]] = {}
    for student in list_students():
        by_dept.setdefault(student["department"], []).append(float(student["marks"]))
    labels = sorted(by_dept)
    means = [round(sum(by_dept[name]) / len(by_dept[name]), 1) for name in labels]
    draw_chart("Average marks by department", "Calculated from current student records", labels, means, color="#356ae6", chart_type="bar", value_label="Average marks", suffix=" / 100")
    records = list_students()
    if records:
        st.markdown(student_table_html(records), unsafe_allow_html=True)
    else:
        st.info("Academic insights will appear when student records are added.")

elif page == "Academic Setup":
    page_heading(page, "Configure the academic reference data used by enrollments and examinations.", ":material/account_tree:")
    if academic_schema_ready():
        render_academic_setup(can_write)
    else:
        st.info("Academic tables are not installed in this database. Use migrate_database.py with a source and a new target path.")

elif page == "Enrollments & Results":
    page_heading(page, "Record verified course enrollments, examinations, and marks.", ":material/assignment:")
    if academic_schema_ready():
        render_enrollments_and_results(can_write, current_user["user_id"])
    else:
        st.info("Academic tables are not installed in this database. Use migrate_database.py with a source and a new target path.")

elif page == "Reports and Analytics":
    page_heading(page, "Export the current student register and review operational totals.", ":material/analytics:")
    total, active, inactive, average = st.columns(4)
    total.metric("Total students", f"{stats['total_students']:,}", border=True)
    active.metric("Active", f"{stats['active_students']:,}", border=True)
    inactive.metric("Inactive", f"{stats['inactive_students']:,}", border=True)
    average.metric("Average marks", f"{stats['average_marks']:.1f}", border=True)
    records = list_students()
    st.subheader("Download reports")
    if records:
        csv_col, excel_col, pdf_col = st.columns(3)
        csv_col.download_button("Download CSV", students_csv(records), "students.csv", "text/csv", icon=":material/download:", width="stretch")
        excel_data = students_excel(records)
        if excel_data:
            excel_col.download_button("Download Excel", excel_data, "students.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/table_view:", width="stretch")
        else:
            excel_col.caption("Excel export is available when openpyxl is installed.")
        pdf_data = students_pdf(records)
        if pdf_data:
            pdf_col.download_button("Download PDF", pdf_data, "students.pdf", "application/pdf", icon=":material/picture_as_pdf:", width="stretch")
        else:
            pdf_col.caption("PDF export is available when reportlab is installed.")
    else:
        st.info("Add students to enable report exports.")

elif page == "User Management":
    page_heading(page, "Workspace access and account administration.", ":material/manage_accounts:")
    users = list_users()
    active_users = [user for user in users if user["is_active"]]
    admins = [user for user in active_users if user["role"] == "Admin"]
    user_total_col, user_active_col, admin_col = st.columns(3)
    user_total_col.metric("Workspace accounts", f"{len(users):,}", border=True)
    user_active_col.metric("Active accounts", f"{len(active_users):,}", border=True)
    admin_col.metric("Administrators", f"{len(admins):,}", border=True)
    with st.container(border=True):
        st.markdown("**Workspace accounts**")
        st.caption("Roles control which sections and student actions each account can use.")
        for user in users:
            columns = st.columns([3, 3, 1.5, 2])
            columns[0].markdown(f"**{escape(user['name'])}**")
            columns[1].write(user["email"])
            columns[2].badge(user["role"], color="blue" if user["role"] == "Admin" else "green" if user["role"] == "Staff" else "gray")
            columns[3].badge("Active" if user["is_active"] else "Inactive", color="green" if user["is_active"] else "red")
            columns[3].caption(f"Added {user['created_at'][:10]}")
    with st.expander("Add an account", icon=":material/person_add:"):
        with st.form("create_user_form", clear_on_submit=True):
            name = st.text_input("Full name")
            email = st.text_input("Email address")
            password = st.text_input("Temporary password", type="password", help="At least 12 characters. Share it with the user securely.")
            role = st.selectbox("Role", ["Admin", "Staff", "Viewer"])
            create = st.form_submit_button("Create account", type="primary")
        if create:
            error = validate_account(name, email, password)
            if error:
                st.error(error)
            else:
                try:
                    create_user(name, email, hash_password(password), role)
                    st.success("Account created.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("An account with that email address already exists.")
                except sqlite3.Error as error:
                    st.error(f"The account could not be created: {error}")
    account_options = {f"{user['name']} · {user['email']} · {user['role']}": user for user in users}
    if account_options:
        with st.expander("Manage account access", icon=":material/manage_accounts:"):
            selected_label = st.selectbox("Account", list(account_options), key="managed_user")
            managed_user = account_options[selected_label]
            role_col, access_col = st.columns(2)
            with role_col:
                with st.form("change_user_role_form"):
                    new_role = st.selectbox("Workspace role", ["Admin", "Staff", "Viewer"], index=["Admin", "Staff", "Viewer"].index(managed_user["role"]), key=f"user_role_{managed_user['user_id']}")
                    change_role = st.form_submit_button("Update role")
                if change_role:
                    try:
                        set_user_role(managed_user["user_id"], new_role)
                        st.success("Account role updated.")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
                    except sqlite3.Error as error:
                        st.error(f"The account role could not be updated: {error}")
            with access_col:
                action = "Deactivate" if managed_user["is_active"] else "Reactivate"
                if st.button(f"{action} account", disabled=managed_user["user_id"] == current_user["user_id"], key="toggle_user_access"):
                    try:
                        set_user_active(managed_user["user_id"], not bool(managed_user["is_active"]))
                        st.success(f"Account {action.lower()}d.")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
                    except sqlite3.Error as error:
                        st.error(f"Account access could not be changed: {error}")
                if managed_user["user_id"] == current_user["user_id"]:
                    st.caption("Sign in as another administrator to deactivate your own account.")
            with st.form("reset_user_password_form"):
                new_password = st.text_input("Set a new password", type="password", help="At least 12 characters.")
                confirm_password = st.text_input("Confirm new password", type="password")
                reset_password = st.form_submit_button("Reset password")
            if reset_password:
                error = validate_account(managed_user["name"], managed_user["email"], new_password)
                if error:
                    st.error(error)
                elif new_password != confirm_password:
                    st.error("The passwords do not match.")
                else:
                    try:
                        update_user_password(managed_user["user_id"], hash_password(new_password))
                        st.success("Password updated.")
                        st.rerun()
                    except (ValueError, sqlite3.Error) as error:
                        st.error(f"The password could not be updated: {error}")

else:
    page_heading(page, "Workspace configuration and data storage.", ":material/settings:")
    with st.container(border=True):
        st.markdown("**Database**")
        st.write(str(get_database_path()))
        st.caption("An existing database is upgraded in place with additive columns and tables. Existing student records are preserved.")
    with st.container(border=True):
        st.markdown("**Workspace status**")
        st.write(f"{stats['total_students']:,} student profiles · {len(list_departments())} departments")
        st.caption("Attendance and fee rates stay marked as not recorded until source records are entered.")
