from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

import pandas as pd
from passlib.context import CryptContext
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from main import (
    SessionLocal,
    User,
    Course,
    Section,
    Enrollment,
)

try:
    from main import TeacherOfficeHourRule
except ImportError:
    TeacherOfficeHourRule = None

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


REQUIRED_COLUMNS = {
    "teacher_id",
    "teacher_name",
    "teacher_email",
    "teacher_password",
    "student_id",
    "student_name",
    "student_email",
    "student_password",
    "course_id",
    "course_title",
    "section_id",
    "section_name",
    "required_attendance_percent",
}


OFFICE_HOUR_REQUIRED_COLUMNS = {
    "rule_id",
    "teacher_id",
    "term_name",
    "term_start_date",
    "term_end_date",
    "day_of_week",
    "start_time",
    "end_time",
    "slot_duration_minutes",
    "location",
    "meeting_type",
    "approval_required",
    "is_active",
}


def resolve_dataset_path() -> Path:
    candidates = [
        Path(os.getenv("DATASET_PATH", "")).expanduser() if os.getenv("DATASET_PATH") else None,
        Path("full_university_dataset.csv"),
        Path("/mnt/data/full_university_dataset.csv"),
        Path("dataset/full_university_dataset.csv"),
    ]

    for candidate in candidates:
        if candidate and candidate.exists() and candidate.is_file():
            return candidate

    raise FileNotFoundError(
        "Dataset file not found. Checked: DATASET_PATH, ./full_university_dataset.csv, "
        "/mnt/data/full_university_dataset.csv, ./dataset/full_university_dataset.csv"
    )


def resolve_office_hours_path() -> Path | None:
    candidates = [
        Path(os.getenv("OFFICE_HOURS_DATASET_PATH", "")).expanduser()
        if os.getenv("OFFICE_HOURS_DATASET_PATH")
        else None,
        Path("teacher_office_hour_rules.csv"),
        Path("/mnt/data/teacher_office_hour_rules.csv"),
        Path("dataset/teacher_office_hour_rules.csv"),
    ]

    for candidate in candidates:
        if candidate and candidate.exists() and candidate.is_file():
            return candidate

    return None


def normalize_email(value: object) -> str:
    email = str(value).strip().lower()
    if not email or "@" not in email:
        raise ValueError(f"Invalid email: {value!r}")
    return email


def normalize_text(value: object, field_name: str) -> str:
    text_value = str(value).strip()
    if not text_value:
        raise ValueError(f"Empty value for {field_name}")
    return text_value


def normalize_int(value: object, field_name: str) -> int:
    if pd.isna(value):
        raise ValueError(f"Missing integer value for {field_name}")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid integer for {field_name}: {value!r}") from exc


def normalize_optional_int(value: object) -> int | None:
    if pd.isna(value):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid optional integer: {value!r}") from exc


def normalize_bool(value: object, field_name: str) -> bool:
    if isinstance(value, bool):
        return value

    text_value = str(value).strip().lower()
    truthy = {"1", "true", "yes", "y"}
    falsy = {"0", "false", "no", "n"}

    if text_value in truthy:
        return True
    if text_value in falsy:
        return False

    raise ValueError(f"Invalid boolean for {field_name}: {value!r}")


def validate_columns(df: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"Dataset is missing required columns: {', '.join(sorted(missing))}"
        )


def validate_office_hour_columns(df: pd.DataFrame) -> None:
    missing = OFFICE_HOUR_REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            "Office hours dataset is missing required columns: "
            f"{', '.join(sorted(missing))}"
        )


def load_dataset(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df.copy()
    df.columns = [str(col).strip() for col in df.columns]
    validate_columns(df)
    return df


def load_office_hours_dataset(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df.copy()
    df.columns = [str(col).strip() for col in df.columns]
    validate_office_hour_columns(df)
    return df


def unique_rows(df: pd.DataFrame, cols: Iterable[str]) -> pd.DataFrame:
    return df[list(cols)].dropna(subset=list(cols)).drop_duplicates()


def truncate_seed_tables(db: Session) -> None:
    db.execute(
        text(
            """
            TRUNCATE TABLE
                enrollments,
                sections,
                courses,
                users
            RESTART IDENTITY CASCADE
            """
        )
    )


def truncate_office_hour_tables(db: Session) -> None:
    if TeacherOfficeHourRule is None:
        return

    table_name = getattr(TeacherOfficeHourRule, "__tablename__", None)
    if not table_name:
        return

    db.execute(
        text(
            f"""
            TRUNCATE TABLE {table_name}
            RESTART IDENTITY CASCADE
            """
        )
    )


def build_teachers(df: pd.DataFrame) -> list[User]:
    teachers_df = unique_rows(
        df,
        ["teacher_id", "teacher_name", "teacher_email", "teacher_password"],
    )

    seen_ids: set[int] = set()
    seen_emails: set[str] = set()
    teachers: list[User] = []

    for _, row in teachers_df.iterrows():
        teacher_id = normalize_int(row["teacher_id"], "teacher_id")
        email = normalize_email(row["teacher_email"])

        if teacher_id in seen_ids:
            raise ValueError(f"Duplicate teacher_id in dataset: {teacher_id}")
        if email in seen_emails:
            raise ValueError(f"Duplicate teacher email in dataset: {email}")

        seen_ids.add(teacher_id)
        seen_emails.add(email)

        teachers.append(
            User(
                id=teacher_id,
                full_name=normalize_text(row["teacher_name"], "teacher_name"),
                email=email,
                password_hash=pwd_context.hash(str(row["teacher_password"])),
                role="teacher",
            )
        )

    return teachers


def build_students(df: pd.DataFrame, reserved_emails: set[str]) -> list[User]:
    students_df = unique_rows(
        df,
        ["student_id", "student_name", "student_email", "student_password"],
    )

    seen_ids: set[int] = set()
    seen_emails: set[str] = set()
    students: list[User] = []

    for _, row in students_df.iterrows():
        student_id = normalize_int(row["student_id"], "student_id")
        email = normalize_email(row["student_email"])

        if student_id in seen_ids:
            raise ValueError(f"Duplicate student_id in dataset: {student_id}")
        if email in seen_emails:
            raise ValueError(f"Duplicate student email in dataset: {email}")
        if email in reserved_emails:
            raise ValueError(f"Email used by both teacher and student: {email}")

        seen_ids.add(student_id)
        seen_emails.add(email)

        students.append(
            User(
                id=student_id,
                full_name=normalize_text(row["student_name"], "student_name"),
                email=email,
                password_hash=pwd_context.hash(str(row["student_password"])),
                role="student",
            )
        )

    return students


def build_courses(df: pd.DataFrame, valid_teacher_ids: set[int]) -> list[Course]:
    courses_df = unique_rows(df, ["course_id", "course_title", "teacher_id"])

    seen_course_ids: set[int] = set()
    courses: list[Course] = []

    for _, row in courses_df.iterrows():
        course_id = normalize_int(row["course_id"], "course_id")
        teacher_id = normalize_int(row["teacher_id"], "teacher_id")

        if course_id in seen_course_ids:
            raise ValueError(f"Duplicate course_id in dataset: {course_id}")
        if teacher_id not in valid_teacher_ids:
            raise ValueError(
                f"Course {course_id} references missing teacher_id {teacher_id}"
            )

        seen_course_ids.add(course_id)

        courses.append(
            Course(
                id=course_id,
                title=normalize_text(row["course_title"], "course_title"),
                teacher_id=teacher_id,
            )
        )

    return courses


def build_sections(df: pd.DataFrame, valid_course_ids: set[int]) -> list[Section]:
    sections_df = unique_rows(df, ["section_id", "course_id", "section_name"])

    seen_section_ids: set[int] = set()
    sections: list[Section] = []

    for _, row in sections_df.iterrows():
        section_id = normalize_int(row["section_id"], "section_id")
        course_id = normalize_int(row["course_id"], "course_id")

        if section_id in seen_section_ids:
            raise ValueError(f"Duplicate section_id in dataset: {section_id}")
        if course_id not in valid_course_ids:
            raise ValueError(
                f"Section {section_id} references missing course_id {course_id}"
            )

        seen_section_ids.add(section_id)

        sections.append(
            Section(
                id=section_id,
                course_id=course_id,
                name=normalize_text(row["section_name"], "section_name"),
            )
        )

    return sections


def build_enrollments(
    df: pd.DataFrame,
    valid_student_ids: set[int],
    valid_course_ids: set[int],
    valid_section_ids: set[int],
) -> list[Enrollment]:
    enrollments_df = (
        df[["student_id", "course_id", "section_id", "required_attendance_percent"]]
        .dropna(subset=["student_id", "course_id", "required_attendance_percent"])
        .drop_duplicates(subset=["student_id", "course_id"])
    )

    seen_keys: set[tuple[int, int]] = set()
    enrollments: list[Enrollment] = []

    for _, row in enrollments_df.iterrows():
        student_id = normalize_int(row["student_id"], "student_id")
        course_id = normalize_int(row["course_id"], "course_id")
        section_id = normalize_optional_int(row["section_id"])
        required_attendance_percent = normalize_int(
            row["required_attendance_percent"],
            "required_attendance_percent",
        )

        if student_id not in valid_student_ids:
            raise ValueError(
                f"Enrollment references missing student_id {student_id}"
            )
        if course_id not in valid_course_ids:
            raise ValueError(
                f"Enrollment references missing course_id {course_id}"
            )
        if section_id is not None and section_id not in valid_section_ids:
            raise ValueError(
                f"Enrollment references missing section_id {section_id}"
            )
        if required_attendance_percent < 0 or required_attendance_percent > 100:
            raise ValueError(
                f"required_attendance_percent must be between 0 and 100 for student_id={student_id}, course_id={course_id}"
            )

        key = (student_id, course_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate enrollment in dataset: {key}")

        seen_keys.add(key)

        enrollments.append(
            Enrollment(
                student_id=student_id,
                course_id=course_id,
                section_id=section_id,
                required_attendance_percent=required_attendance_percent,
            )
        )

    return enrollments


def build_office_hour_rules(
    df: pd.DataFrame,
    valid_teacher_ids: set[int],
):
    if TeacherOfficeHourRule is None:
        return []

    office_df = unique_rows(
        df,
        [
            "rule_id",
            "teacher_id",
            "term_name",
            "term_start_date",
            "term_end_date",
            "day_of_week",
            "start_time",
            "end_time",
            "slot_duration_minutes",
            "location",
            "meeting_type",
            "approval_required",
            "is_active",
        ],
    )

    seen_rule_ids: set[int] = set()
    rules = []

    for _, row in office_df.iterrows():
        rule_id = normalize_int(row["rule_id"], "rule_id")
        teacher_id = normalize_int(row["teacher_id"], "teacher_id")

        if rule_id in seen_rule_ids:
            raise ValueError(f"Duplicate office hour rule_id in dataset: {rule_id}")
        if teacher_id not in valid_teacher_ids:
            raise ValueError(
                f"Office hour rule {rule_id} references missing teacher_id {teacher_id}"
            )

        seen_rule_ids.add(rule_id)

        rules.append(
            TeacherOfficeHourRule(
                id=rule_id,
                teacher_id=teacher_id,
                term_name=normalize_text(row["term_name"], "term_name"),
                term_start_date=normalize_text(row["term_start_date"], "term_start_date"),
                term_end_date=normalize_text(row["term_end_date"], "term_end_date"),
                day_of_week=normalize_text(row["day_of_week"], "day_of_week"),
                start_time=normalize_text(row["start_time"], "start_time"),
                end_time=normalize_text(row["end_time"], "end_time"),
                slot_duration_minutes=normalize_int(
                    row["slot_duration_minutes"], "slot_duration_minutes"
                ),
                location=normalize_text(row["location"], "location"),
                meeting_type=normalize_text(row["meeting_type"], "meeting_type"),
                approval_required=normalize_bool(
                    row["approval_required"], "approval_required"
                ),
                is_active=normalize_bool(row["is_active"], "is_active"),
            )
        )

    return rules


def seed(reset: bool = True) -> None:
    db = SessionLocal()

    try:
        dataset_path = resolve_dataset_path()
        print(f"[seed] Loading dataset: {dataset_path}")

        df = load_dataset(dataset_path)

        teachers = build_teachers(df)
        teacher_emails = {teacher.email for teacher in teachers}
        students = build_students(df, reserved_emails=teacher_emails)

        teacher_ids = {teacher.id for teacher in teachers}
        student_ids = {student.id for student in students}

        courses = build_courses(df, valid_teacher_ids=teacher_ids)
        course_ids = {course.id for course in courses}

        sections = build_sections(df, valid_course_ids=course_ids)
        section_ids = {section.id for section in sections}

        enrollments = build_enrollments(
            df,
            valid_student_ids=student_ids,
            valid_course_ids=course_ids,
            valid_section_ids=section_ids,
        )

        office_hours_path = resolve_office_hours_path()

        office_hour_rules = []
        if office_hours_path:
            print(f"[seed] Loading office hours dataset: {office_hours_path}")
            office_df = load_office_hours_dataset(office_hours_path)
            office_hour_rules = build_office_hour_rules(
                office_df,
                valid_teacher_ids=teacher_ids,
            )
        else:
            print("[seed] Office hours dataset not found. Skipping office-hour seed.")

        with db.begin():
            if reset:
                print("[seed] Truncating seed tables...")
                truncate_office_hour_tables(db)
                truncate_seed_tables(db)

            print("[seed] Inserting users...")
            db.add_all(teachers)
            db.add_all(students)
            db.flush()

            print("[seed] Inserting courses...")
            db.add_all(courses)
            db.flush()

            print("[seed] Inserting sections...")
            db.add_all(sections)
            db.flush()

            print("[seed] Inserting enrollments...")
            db.add_all(enrollments)
            db.flush()

            if office_hour_rules:
                print("[seed] Inserting office hour rules...")
                db.add_all(office_hour_rules)
                db.flush()
            elif office_hours_path and TeacherOfficeHourRule is None:
                print(
                    "[seed] Office hours CSV bulundu ama TeacherOfficeHourRule modeli "
                    "main.py içinde olmadığı için seed edilmedi."
                )

        print("[seed] Success.")
        print(
            "[seed] Summary -> "
            f"teachers={len(teachers)}, "
            f"students={len(students)}, "
            f"courses={len(courses)}, "
            f"sections={len(sections)}, "
            f"enrollments={len(enrollments)}, "
            f"office_hour_rules={len(office_hour_rules)}"
        )

    except (ValueError, FileNotFoundError, SQLAlchemyError) as exc:
        db.rollback()
        print(f"[seed] Failed: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    reset_flag = os.getenv("SEED_RESET_DB", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    seed(reset=reset_flag)