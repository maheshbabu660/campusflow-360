# Phase 2B academic data

Phase 2B adds normalized academic reference data, student semester enrollments,
examinations, and per-examination marks. It preserves the Phase 1 tables and
does not infer course or assessment records from the legacy `students.marks`
field.

## Tables

- `departments`: department name, normalized name, optional code, and active state.
- `courses`: course catalog entries owned by a department.
- `semesters`: academic year, term number, label, and inclusive date range.
- `subjects`: course-specific subject catalog entries.
- `student_enrollments`: student, course, and semester relationship, with status.
- `examinations`: course, subject, semester, maximum marks, date, and optional weight.
- `student_marks`: one mark per enrollment and examination, with composite
  foreign keys that ensure the course and semester match on both sides.
- `schema_migrations`: applied schema version history.

Grades are not stored as a duplicate of marks. The results screen shows score
percentage and a Pass/Fail indicator using the existing Phase 1 threshold of
50% of exam maximum. This is clearly labeled; institutions should agree a grade
scale before relying on letter grades or weighted semester outcomes.

## Safe copy-based migration

The migration runner requires both paths and refuses to overwrite an existing
target. It opens the source read-only, copies it with SQLite's backup API, and
applies the additive migration only to the new target. The current original
database is not migrated in place.

After creating and verifying a backup, run the migration from that backup to a
new database path outside the repository. For example in PowerShell:

```powershell
python migrate_database.py `
  --source "$env:TEMP\CampusFlow360-backups\students-before-phase2b.sqlite3" `
  --target "$env:TEMP\CampusFlow360-backups\students-phase2b.sqlite3"

$env:STUDENT_DB_PATH = "$env:TEMP\CampusFlow360-backups\students-phase2b.sqlite3"
streamlit run app.py
```

Do not reuse an existing target path. The command reports preserved Phase 1
row counts, new academic row counts, SQLite integrity, and foreign-key results.
The migration maps existing department labels to department IDs, but leaves
courses, semesters, subjects, enrollments, exams, and marks empty until staff
enter verified data.

## Academic workflow

1. Add departments, courses, subjects, and semesters in **Academic Setup**.
2. Use **Enrollments & Results** to enroll a student in a course and semester.
3. Schedule an examination for a configured course, subject, and semester.
4. Record marks only for students enrolled in that same course and semester.
5. Review recorded percentages and the explicitly labeled 50% threshold result.

Admins and Staff can enter data. Viewers can inspect records but cannot write.
The student directory continues to use the legacy department and overall-mark
fields during this compatibility phase; new student records on a migrated copy
also receive the matching department foreign key.

## Rollback

The migration is additive and transactional. Keep the verified pre-migration
backup. If application validation fails, stop using the migrated copy and point
the app back to the preserved Phase 1 database. Preserve the failed copy for
diagnosis; do not overwrite the backup or original. Restore from backup only
after checking the backup's integrity and row counts.
