# Student Management System

A browser based student operations dashboard built with Python, Streamlit, and SQLite. Manage student profiles, track attendance and fee payments, review academic outcomes, and export reports.

## Features

- Add, edit, and delete student records.
- Search by student ID, name, email, or department; filter by department.
- Store records locally in SQLite with unique IDs and emails and marks constrained to 0–100.
- View data-backed dashboard metrics, enrollment, attendance, and fee charts.
- Record attendance, student fee obligations, fee payments, and active/inactive status.
- Load repeatable demonstration records without replacing existing records.
- Export CSV, Excel, and PDF reports.
- Navigate between overview, student, attendance, fee, academics, reporting, user-management, and settings sections.
- Keep student and workspace account data in the local SQLite database; no remote identity service is required.
- Sign in with local accounts. The first administrator is created during setup; administrators can add accounts, assign roles, reset passwords, and deactivate access.

## Requirements

- Python 3.10 or newer (including `pip`)
- Windows, macOS, or Linux

## Install

Open PowerShell, Terminal, or a shell in this directory. Create a virtual environment:

```bash
python -m venv .venv
```

Activate it in **Windows PowerShell**:

```powershell
.venv\Scripts\Activate.ps1
```

On **macOS / Linux**, activate it with:

```bash
source .venv/bin/activate
```

Install project dependencies (the dashboard uses Streamlit 1.68 or newer; report export dependencies are included):

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If `python` is not recognized on Windows, install Python from python.org and enable **Add Python to PATH**, then reopen the terminal. On some systems use `py` in place of `python`.

## Run the app

From the repository directory, with the environment activated:

```bash
streamlit run app.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) and opens it in your browser. Stop the server with **Ctrl+C** in the terminal. The SQLite database `students.db` is created beside `database.py` on first run and is excluded from Git. To use another location, set `STUDENT_DB_PATH` before starting the app:

```powershell
# PowerShell
$env:STUDENT_DB_PATH = "$PWD\data\students.db"
streamlit run app.py
```

```bash
# macOS / Linux
STUDENT_DB_PATH="$PWD/data/students.db" streamlit run app.py
```

## First steps

Use **Student Management** to search by name, ID, email, or department; filter by department and status; and add, edit, or delete a student. Student IDs and emails must be unique, and marks must be from 0 through 100. **Load demo records** adds five sample students idempotently and never overwrites existing rows.

On first launch, create the workspace administrator. Admin accounts can create Admin, Staff, and Viewer accounts under **User Management**. Staff can manage students, attendance, and fees; Viewers have read-only access. Passwords are stored as salted PBKDF2 hashes in the local database. Use **Sign out** in the sidebar to end a session.

Attendance and payment metrics start as **Not recorded** until attendance and fee obligations are entered. Set a student's fee due when adding or editing them, then enter receipts in **Fee Management**. In **Attendance Management**, choose a date, mark the class register, and save attendance for the day in one submission; individual entries are also available. The app adds new columns and supporting tables to an existing database in place; it does not remove student rows. Existing records receive an Active status and a zero fee due until updated.

## Run tests

The unit tests use Python's built-in `unittest` and a temporary database, so they do not alter your app data:

```bash
python -m unittest discover -s tests -v
```

## Project layout

```text
app.py                 Streamlit user interface and navigation
database.py            SQLite schema, operations, and analytics
validation.py          Shared input validation
presentation.py        Escaped HTML rendering for the student table
exports.py             CSV, Excel, and PDF report exports
authentication.py      Local password hashing and account validation
tests/test_database.py Database and validation unit tests
tests/test_presentation.py Table rendering and escaping tests
tests/test_exports.py  CSV export tests
tests/test_authentication.py Password hashing and validation tests
requirements.txt       Runtime dependencies
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for change and pull request guidance.

## Publish to GitHub

Create an empty repository on GitHub, then run these commands from this project directory (replace the remote URL):

```bash
git init -b main
git add .
git commit -m "Add Student Management System"
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

The `.gitignore` excludes the local database, environment, caches, and Streamlit secrets. Check `git status` before pushing to confirm local data is not staged.
