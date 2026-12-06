# Contributing

Thanks for helping improve the Student Management System. Keep changes focused and preserve existing add, edit, delete, search, filter, dashboard, and SQLite behavior unless a change explicitly improves it.

## Set up locally

Use Python 3.10 or newer. Create a virtual environment and install the dependencies as described in [README.md](README.md):

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Activate `.venv` using the command for your shell before running the app or tests.

## Make a change

- Keep UI code in `app.py`, persistence in `database.py`, and shared input rules in `validation.py`.
- Use parameterized SQL for all user supplied data. Preserve database constraints and close connections reliably.
- Add or update `unittest` cases for behavior changes, including validation boundaries and database failures where relevant.
- Do not commit `students.db`, credentials, virtual environments, caches, or other local data.
- Keep dependencies in `requirements.txt` and document new setup steps in `README.md`.

## Verify before opening a pull request

```bash
python -m unittest discover -s tests -v
streamlit run app.py
```

For UI changes, manually check the directory, add form, edit/delete flow, search/filter controls, and dashboard at a desktop and narrow browser width. For persistence changes, verify existing databases still open and sample data does not overwrite user records.

## Pull requests

Use a concise, imperative title (for example, `Improve student search`). Include the reason for the change, a summary of user-visible behavior, the checks you ran, and screenshots for visual changes. Link related issues when available and call out database schema changes or migration needs.
