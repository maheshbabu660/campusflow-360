# Repository Guidelines

## Project Structure

- `app.py` contains the Streamlit interface and demo records.
- `database.py` owns SQLite schema setup and CRUD/query functions.
- `validation.py` centralizes student input rules.
- `presentation.py` renders the directory table with escaped HTML.
- `tests/test_database.py` tests persistence and validation using temporary databases.
- `tests/test_presentation.py` checks table rendering and HTML escaping.
- `README.md` documents setup and use; `CONTRIBUTING.md` describes the contribution workflow.

Keep UI, persistence, and validation responsibilities in their respective modules. Do not commit `students.db` or other generated/local data.

## Setup and Commands

Use Python 3.10 or newer and install dependencies in a virtual environment:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
python -m unittest discover -s tests -v
```

The app creates `students.db` automatically. Set `STUDENT_DB_PATH` to store it elsewhere.

## Style and Data Safety

Use descriptive `snake_case` names and standard-library type hints. Keep student input validation in `validation.py`; validate before writes and keep database constraints aligned with those rules. Use parameterized SQL for values and close every SQLite connection. Demo seeding must preserve existing records.

## Tests and Pull Requests

Add `unittest` coverage for behavior changes, especially validation boundaries and database errors. Tests should use temporary database files and must not alter the user's local database. Before a pull request, run the test command and launch the Streamlit app. Pull requests should explain the change, list checks, include screenshots for visual changes, and mention schema or migration impacts.

## Security

Keep credentials out of source control. The `.gitignore` excludes local databases, virtual environments, caches, and Streamlit secrets.
