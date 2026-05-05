"""
Initialize the database catalog.

Student records are intentionally not seeded here. Registration now generates
roll number, email, courses, timetable, quizzes, assignments, fees, attendance,
and face metadata from the backend pipeline.
"""

import sys

from sqlalchemy import inspect


def init_database():
    print("=" * 70)
    print("Database Initialization")
    print("=" * 70)

    try:
        from app import (
            COURSE_CATALOG,
            app,
            db,
            ensure_course_catalog,
            ensure_course_quizzes_and_assignments,
            ensure_semester_timetable,
        )

        with app.app_context():
            existing_tables = bool(inspect(db.engine).get_table_names())
            if existing_tables:
                response = input("Reset database before initializing? (y/N): ").strip().lower()
                if response == "y":
                    db.drop_all()

            db.create_all()

            for department in COURSE_CATALOG:
                for semester in range(1, 9):
                    courses = ensure_course_catalog(department, semester)
                    ensure_semester_timetable(courses)
                    ensure_course_quizzes_and_assignments(courses)

            db.session.commit()

        print("Database ready.")
        print("Register a student from /register to generate student-specific data.")
        return True
    except ImportError as exc:
        print(f"Import error: {exc}")
        print("Install dependencies with: pip install -r requirements.txt")
        return False
    except Exception as exc:
        print(f"Database initialization failed: {exc}")
        return False


def main():
    sys.exit(0 if init_database() else 1)


if __name__ == "__main__":
    main()
