from __future__ import annotations

import math
import os
import re
import secrets
import pandas as pd
from datetime import date, datetime, time, timedelta
from typing import Generator, Optional

import joblib
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Security, status, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5433/smart_classroom",
).replace("localhost:5432", "localhost:5433")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
DEFAULT_CAMPUS_LAT = 41.088296
DEFAULT_CAMPUS_LON = 28.952030
DEFAULT_ALLOWED_RADIUS_M = 400
MIN_ATTENDANCE_SESSIONS_FOR_RISK = 12

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

app = FastAPI(title="Smart Classroom Backend", version="3.0.1")
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ASSIGNMENT_UPLOAD_DIR = UPLOAD_DIR / "assignments"
SUBMISSION_UPLOAD_DIR = UPLOAD_DIR / "submissions"

ASSIGNMENT_UPLOAD_DIR.mkdir(exist_ok=True)
SUBMISSION_UPLOAD_DIR.mkdir(exist_ok=True)

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ACADEMIC_RISK_MODEL_PATH = Path("academic_risk_model.pkl")

academic_risk_model = None
if ACADEMIC_RISK_MODEL_PATH.exists():
    academic_risk_model = joblib.load(ACADEMIC_RISK_MODEL_PATH)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, index=True)


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token = Column(String, unique=True, nullable=False, index=True)
    is_revoked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)


class Section(Base):
    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint("course_id", "name", name="uq_section_course_name"),
    )

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    name = Column(String, nullable=False)


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_enrollment_student_course"),
    )

    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=True)
    required_attendance_percent = Column(Integer, nullable=False, default=70)



class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    token = Column(String, unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)

    campus_lat = Column(Float, nullable=False)
    campus_lon = Column(Float, nullable=False)
    allowed_radius_m = Column(Integer, default=DEFAULT_ALLOWED_RADIUS_M, nullable=False)

    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
    )

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("attendance_sessions.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=True)

    status = Column(String, nullable=False)
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)
    distance_m = Column(Float, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    due_date = Column(DateTime, nullable=True)
    max_points = Column(Integer, nullable=False, default=100)
    file_name = Column(String, nullable=True)
    file_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "student_id", name="uq_submission_assignment_student"),
    )

    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    content = Column(String, nullable=True)
    file_name = Column(String, nullable=True)
    file_url = Column(String, nullable=True)
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    grade = Column(Integer, nullable=True)
    graded_at = Column(DateTime, nullable=True)
    graded_by = Column(Integer, ForeignKey("users.id"), nullable=True)


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    message = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
class AnnouncementComment(Base):
    __tablename__ = "announcement_comments"

    id = Column(Integer, primary_key=True)
    announcement_id = Column(Integer, ForeignKey("announcements.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    message = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class CourseMaterial(Base):
    __tablename__ = "course_materials"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    material_type = Column(String, nullable=False)
    url = Column(String, nullable=False)
    description = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ClassSchedule(Base):
    __tablename__ = "class_schedules"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    day_of_week = Column(String, nullable=False)
    start_time = Column(String, nullable=False)
    end_time = Column(String, nullable=False)
    classroom = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class TeacherOfficeHourRule(Base):
    __tablename__ = "teacher_office_hour_rules"

    id = Column(Integer, primary_key=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    term_name = Column(String, nullable=False)
    term_start_date = Column(String, nullable=False)  
    term_end_date = Column(String, nullable=False)    
    day_of_week = Column(String, nullable=False)
    start_time = Column(String, nullable=False)      
    end_time = Column(String, nullable=False)         
    slot_duration_minutes = Column(Integer, nullable=False, default=10)
    location = Column(String, nullable=False)
    meeting_type = Column(String, nullable=False)     
    approval_required = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class OfficeHourAppointment(Base):
    __tablename__ = "office_hour_appointments"
    __table_args__ = (
        UniqueConstraint("teacher_id", "appointment_start", name="uq_teacher_appointment_start"),
    )

    id = Column(Integer, primary_key=True)
    rule_id = Column(Integer, ForeignKey("teacher_office_hour_rules.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    appointment_start = Column(DateTime, nullable=False, index=True)
    appointment_end = Column(DateTime, nullable=False)

    purpose = Column(String, nullable=False)
    status = Column(String, nullable=False, default="pending")
    teacher_response_note = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=255)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    expires_at: str
    user: dict

class StartAttendanceRequest(BaseModel):
    course_id: int
    duration_seconds: int = Field(default=60, gt=0, le=7200)
    allowed_radius_m: int = Field(default=DEFAULT_ALLOWED_RADIUS_M, gt=0, le=5000)
    campus_lat: float = DEFAULT_CAMPUS_LAT
    campus_lon: float = DEFAULT_CAMPUS_LON


class RefreshAttendanceRequest(BaseModel):
    session_id: int
    extend_seconds: int = Field(default=60, gt=0, le=7200)


class MarkAttendanceRequest(BaseModel):
    token: str = Field(min_length=1, max_length=255)
    lat: float
    lon: float
    accuracy_m: Optional[float] = None
    
class TeacherManualAttendanceUpdateRequest(BaseModel):
    session_id: int
    student_id: int
    status: str = Field(min_length=1, max_length=20)

class EndAttendanceRequest(BaseModel):
    session_id: int


class AssignmentCreate(BaseModel):
    course_id: int
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    due_date_iso: Optional[str] = None
    max_points: int = Field(default=100, gt=0, le=1000)


class SubmissionCreate(BaseModel):
    assignment_id: int
    content: str = Field(min_length=1)


class GradeSubmissionRequest(BaseModel):
    submission_id: int
    grade: int = Field(ge=0)


class AnnouncementCreate(BaseModel):
    course_id: int
    title: str = Field(min_length=1, max_length=255)
    message: str = Field(min_length=1)
    
class AnnouncementCommentCreate(BaseModel):
    announcement_id: int
    message: str = Field(min_length=1, max_length=1000)


class CourseMaterialCreate(BaseModel):
    course_id: int
    title: str = Field(min_length=1, max_length=255)
    material_type: str = Field(min_length=1, max_length=50)
    url: str = Field(min_length=1, max_length=2048)
    description: str = ""


class ClassScheduleCreate(BaseModel):
    course_id: int
    day_of_week: str
    start_time: str
    end_time: str
    classroom: str = Field(min_length=1, max_length=255)


class TeacherOfficeHourRuleCreate(BaseModel):
    term_name: str = Field(min_length=1, max_length=255)
    term_start_date: str
    term_end_date: str
    day_of_week: str
    start_time: str
    end_time: str
    slot_duration_minutes: int = Field(default=10, ge=5, le=120)
    location: str = Field(min_length=1, max_length=255)
    meeting_type: str = Field(min_length=1, max_length=50)
    approval_required: bool = True
    is_active: bool = True


class OfficeHourAppointmentCreate(BaseModel):
    rule_id: int
    appointment_start_iso: str
    purpose: str = Field(min_length=1, max_length=1000)


class AppointmentDecisionRequest(BaseModel):
    teacher_response_note: str = ""
    action: str = Field(min_length=1, max_length=20)

class AppointmentCancelRequest(BaseModel):
    cancel_note: str = ""
    
class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=255)
    new_password: str = Field(min_length=6, max_length=255)


class MeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: str

class AcademicRiskPredictionRequest(BaseModel):
    selected_course_attendance: float = Field(ge=0, le=100)
    selected_course_avg_grade: float = Field(ge=0, le=100)
    other_courses_avg_attendance: float = Field(ge=0, le=100)
    other_courses_avg_grade: float = Field(ge=0, le=100)
    failed_courses_count: int = Field(ge=0)
    courses_below_attendance_threshold: int = Field(ge=0)

DAY_NAME_TO_WEEKDAY = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}

VALID_APPOINTMENT_STATUSES = {
    "pending",
    "approved",
    "rejected",
    "cancelled",
    "completed",
    "expired",
}


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_text(value: Optional[str]) -> str:
    return (value or "").strip()


def parse_iso(dt_iso: Optional[str]) -> Optional[datetime]:
    if not dt_iso:
        return None
    try:
        return datetime.fromisoformat(dt_iso)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid due_date_iso. Use ISO format like 2026-03-18T14:30:00",
        ) from exc


def parse_date_string(date_str: str, field_name: str) -> date:
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} must be in YYYY-MM-DD format",
        ) from exc


def validate_time_string(value: str, field_name: str) -> None:
    if not re.fullmatch(r"^(?:[01]\d|2[0-3]):[0-5]\d$", value):
        raise HTTPException(status_code=400, detail=f"{field_name} must be in HH:MM format")


def parse_time_string(value: str, field_name: str) -> time:
    validate_time_string(value, field_name)
    return datetime.strptime(value, "%H:%M").time()


def parse_datetime_string(value: str, field_name: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} must be ISO format like 2026-03-25T10:00:00",
        ) from exc


def combine_date_time(d: date, t: time) -> datetime:
    return datetime.combine(d, t)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (math.sin(dphi / 2) ** 2) + math.cos(phi1) * math.cos(phi2) * (math.sin(dlambda / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def validate_lat_lon(lat: float, lon: float) -> None:
    if not (-90 <= lat <= 90):
        raise HTTPException(status_code=400, detail="Latitude must be between -90 and 90")
    if not (-180 <= lon <= 180):
        raise HTTPException(status_code=400, detail="Longitude must be between -180 and 180")


def validate_url(url: str) -> None:
    cleaned = normalize_text(url)
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise HTTPException(status_code=400, detail="url must start with http:// or https://")
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt", ".png", ".jpg", ".jpeg"}

def save_upload_file(upload_file: UploadFile, target_dir: Path) -> dict:
    original_name = upload_file.filename or "uploaded_file"
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only pdf, doc, docx, txt, png, jpg, jpeg files are allowed",
        )

    safe_name = f"{secrets.token_hex(16)}{extension}"
    file_path = target_dir / safe_name

    with open(file_path, "wb") as buffer:
        buffer.write(upload_file.file.read())

    return {
        "file_name": original_name,
        "file_url": f"/uploads/{target_dir.name}/{safe_name}",
    }

def get_user_or_404(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def get_course_or_404(db: Session, course_id: int) -> Course:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


def get_section_or_404(db: Session, section_id: int) -> Section:
    section = db.query(Section).filter(Section.id == section_id).first()
    if not section:
        raise HTTPException(status_code=404, detail="Section not found")
    return section


def get_assignment_or_404(db: Session, assignment_id: int) -> Assignment:
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return assignment


def get_submission_or_404(db: Session, submission_id: int) -> Submission:
    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return submission


def get_attendance_session_or_404(db: Session, session_id: int) -> AttendanceSession:
    session = db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def get_rule_or_404(db: Session, rule_id: int) -> TeacherOfficeHourRule:
    rule = db.query(TeacherOfficeHourRule).filter(TeacherOfficeHourRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Office hour rule not found")
    return rule


def get_appointment_or_404(db: Session, appointment_id: int) -> OfficeHourAppointment:
    appointment = db.query(OfficeHourAppointment).filter(
        OfficeHourAppointment.id == appointment_id
    ).first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return appointment


def ensure_role(user: User, role: str) -> User:
    if user.role != role:
        raise HTTPException(status_code=403, detail=f"Only {role}s can perform this action")
    return user


def ensure_teacher_owns_course(user: User, course: Course) -> None:
    ensure_role(user, "teacher")
    if course.teacher_id != user.id:
        raise HTTPException(status_code=403, detail="Teacher does not own this course")


def get_enrollment(db: Session, student_id: int, course_id: int) -> Optional[Enrollment]:
    return db.query(Enrollment).filter(
        Enrollment.student_id == student_id,
        Enrollment.course_id == course_id,
    ).first()


def ensure_student_enrolled(db: Session, student_id: int, course_id: int) -> Enrollment:
    enrollment = get_enrollment(db, student_id, course_id)
    if not enrollment:
        raise HTTPException(status_code=403, detail="Student is not enrolled in this course")
    return enrollment


def ensure_user_can_access_course(db: Session, user: User, course: Course) -> None:
    if user.role == "teacher":
        if course.teacher_id != user.id:
            raise HTTPException(status_code=403, detail="Teacher cannot access this course")
        return

    if user.role == "student":
        ensure_student_enrolled(db, user.id, course.id)
        return

    raise HTTPException(status_code=403, detail="Unsupported role")


def normalize_material_type(material_type: str) -> str:
    value = normalize_text(material_type).lower()
    allowed_types = {"pdf", "sunum", "link"}
    if value not in allowed_types:
        raise HTTPException(status_code=400, detail="material_type must be one of: pdf, sunum, link")
    return value


def validate_day_of_week(day: str) -> None:
    if day not in DAY_NAME_TO_WEEKDAY:
        raise HTTPException(
            status_code=400,
            detail="day_of_week must be one of: Pazartesi, Salı, Çarşamba, Perşembe, Cuma, Cumartesi, Pazar",
        )


def validate_meeting_type(meeting_type: str) -> str:
    value = normalize_text(meeting_type).lower()
    if value not in {"online", "offline"}:
        raise HTTPException(status_code=400, detail="meeting_type must be 'online' or 'offline'")
    return value


def validate_appointment_action(action: str) -> str:
    value = normalize_text(action).lower()
    if value not in {"approve", "reject"}:
        raise HTTPException(status_code=400, detail="action must be 'approve' or 'reject'")
    return value

def refresh_appointment_status(appointment: OfficeHourAppointment) -> OfficeHourAppointment:
    now = datetime.utcnow()

    if appointment.status == "approved" and appointment.appointment_end < now:
        appointment.status = "completed"
        appointment.reviewed_at = now

    elif appointment.status == "pending" and appointment.appointment_end < now:
        appointment.status = "expired"
        appointment.reviewed_at = now

    return appointment


def refresh_appointments_statuses(db: Session, appointments: list[OfficeHourAppointment]) -> None:
    changed = False

    for appointment in appointments:
        old_status = appointment.status
        refresh_appointment_status(appointment)

        if appointment.status != old_status:
            changed = True

    if changed:
        db.commit()


def create_access_token(db: Session, user_id: int) -> AuthToken:
    expires_at = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    token_value = secrets.token_urlsafe(48)

    token = AuthToken(
        user_id=user_id,
        token=token_value,
        expires_at=expires_at,
        is_revoked=False,
    )
    db.add(token)
    db.commit()
    db.refresh(token)
    return token


def revoke_token(db: Session, token_value: str) -> None:
    token = db.query(AuthToken).filter(AuthToken.token == token_value).first()
    if token and not token.is_revoked:
        token.is_revoked = True
        db.commit()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header",
        )

    token_value = credentials.credentials
    db_token = db.query(AuthToken).filter(AuthToken.token == token_value).first()
    if not db_token:
        raise HTTPException(status_code=401, detail="Invalid token")

    if db_token.is_revoked:
        raise HTTPException(status_code=401, detail="Token revoked")

    if datetime.utcnow() > db_token.expires_at:
        db_token.is_revoked = True
        db.commit()
        raise HTTPException(status_code=401, detail="Token expired")

    return get_user_or_404(db, db_token.user_id)


def compute_attendance_percent(db: Session, course_id: int, student_id: int) -> dict:
    sessions = db.query(AttendanceSession).filter(AttendanceSession.course_id == course_id).all()
    if not sessions:
        return {"total_sessions": 0, "present_sessions": 0, "attendance_percent": 0.0}

    session_ids = [s.id for s in sessions]

    present_count = db.query(AttendanceRecord).filter(
        AttendanceRecord.session_id.in_(session_ids),
        AttendanceRecord.student_id == student_id,
        AttendanceRecord.status == "present",
    ).count()

    total_sessions = len(session_ids)
    percent = (present_count / total_sessions) * 100.0 if total_sessions > 0 else 0.0

    return {
        "total_sessions": total_sessions,
        "present_sessions": present_count,
        "attendance_percent": round(percent, 2),
    }

def compute_course_avg_grade(db: Session, course_id: int, student_id: int) -> float | None:
    assignments = db.query(Assignment).filter(Assignment.course_id == course_id).all()
    assignment_ids = [a.id for a in assignments]

    if not assignment_ids:
        return None

    graded = db.query(Submission).filter(
        Submission.student_id == student_id,
        Submission.assignment_id.in_(assignment_ids),
        Submission.grade.isnot(None),
    ).all()

    if not graded:
        return None

    return round(sum(x.grade for x in graded) / len(graded), 2)


def compute_other_courses_metrics(db: Session, student_id: int, selected_course_id: int) -> dict:
    enrollments = db.query(Enrollment).filter(
        Enrollment.student_id == student_id,
        Enrollment.course_id != selected_course_id,
    ).all()

    if not enrollments:
        return {
            "other_courses_count": 0,
            "other_courses_avg_attendance": 0.0,
            "other_courses_avg_grade": 0.0,
            "failed_courses_count": 0,
            "courses_below_attendance_threshold": 0,
        }

    attendance_values = []
    grade_values = []
    failed_courses_count = 0
    courses_below_attendance_threshold = 0

    for enrollment in enrollments:
        attendance = compute_attendance_percent(db, enrollment.course_id, student_id)
        avg_grade = compute_course_avg_grade(db, enrollment.course_id, student_id)

        attendance_percent = attendance["attendance_percent"]
        attendance_values.append(attendance_percent)

        if avg_grade is not None:
            grade_values.append(avg_grade)

        if attendance_percent < enrollment.required_attendance_percent:
            courses_below_attendance_threshold += 1

        if attendance_percent < enrollment.required_attendance_percent or (
            avg_grade is not None and avg_grade < 50
        ):
            failed_courses_count += 1

    other_courses_avg_attendance = round(
        sum(attendance_values) / len(attendance_values), 2
    ) if attendance_values else 0.0

    other_courses_avg_grade = round(
        sum(grade_values) / len(grade_values), 2
    ) if grade_values else 0.0

    return {
        "other_courses_count": len(enrollments),
        "other_courses_avg_attendance": other_courses_avg_attendance,
        "other_courses_avg_grade": other_courses_avg_grade,
        "failed_courses_count": failed_courses_count,
        "courses_below_attendance_threshold": courses_below_attendance_threshold,
    }

def compute_overall_metrics(db: Session, student_id: int) -> dict:
    enrollments = db.query(Enrollment).filter(
        Enrollment.student_id == student_id
    ).all()

    if not enrollments:
        return {
            "overall_courses_count": 0,
            "overall_avg_attendance": 0.0,
            "overall_avg_grade": 0.0,
        }

    attendance_values = []
    grade_values = []

    for enrollment in enrollments:
        attendance = compute_attendance_percent(db, enrollment.course_id, student_id)
        avg_grade = compute_course_avg_grade(db, enrollment.course_id, student_id)

        attendance_values.append(attendance["attendance_percent"])

        if avg_grade is not None:
            grade_values.append(avg_grade)

    overall_avg_attendance = round(
        sum(attendance_values) / len(attendance_values), 2
    ) if attendance_values else 0.0

    overall_avg_grade = round(
        sum(grade_values) / len(grade_values), 2
    ) if grade_values else 0.0

    return {
        "overall_courses_count": len(enrollments),
        "overall_avg_attendance": overall_avg_attendance,
        "overall_avg_grade": overall_avg_grade,
    }


def compute_recent_attendance_trend(db: Session, course_id: int, student_id: int) -> str:
    sessions = db.query(AttendanceSession).filter(
        AttendanceSession.course_id == course_id
    ).order_by(AttendanceSession.started_at.desc()).limit(4).all()

    if len(sessions) < 2:
        return "INSUFFICIENT_DATA"

    ordered_sessions = list(reversed(sessions))
    results = []

    for session in ordered_sessions:
        record = db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student_id,
            AttendanceRecord.status == "present",
        ).first()
        results.append(1 if record else 0)

    first_half = results[:len(results)//2]
    second_half = results[len(results)//2:]

    first_avg = sum(first_half) / len(first_half)
    second_avg = sum(second_half) / len(second_half)

    if second_avg > first_avg:
        return "IMPROVING"
    if second_avg < first_avg:
        return "DECLINING"
    return "STABLE"


def compute_recent_grade_trend(db: Session, course_id: int, student_id: int) -> str:
    assignments = db.query(Assignment).filter(
        Assignment.course_id == course_id
    ).order_by(Assignment.created_at.desc()).limit(4).all()

    if len(assignments) < 2:
        return "INSUFFICIENT_DATA"

    ordered_assignments = list(reversed(assignments))
    grades = []

    for assignment in ordered_assignments:
        submission = db.query(Submission).filter(
            Submission.assignment_id == assignment.id,
            Submission.student_id == student_id,
            Submission.grade.isnot(None),
        ).first()
        if submission:
            grades.append(submission.grade)

    if len(grades) < 2:
        return "INSUFFICIENT_DATA"

    half = len(grades) // 2
    first_half = grades[:half]
    second_half = grades[half:]

    first_avg = sum(first_half) / len(first_half)
    second_avg = sum(second_half) / len(second_half)

    if second_avg > first_avg:
        return "IMPROVING"
    if second_avg < first_avg:
        return "DECLINING"
    return "STABLE"


def build_academic_report_interpretation(
    prediction: str | None,
    selected_course_attendance: float,
    selected_course_avg_grade: float | None,
    required_attendance_percent: int,
    recent_attendance_trend: str,
    recent_grade_trend: str,
) -> dict:
    
    if prediction == "PENDING":
        academic_status = "Pending"
        interpretation = (
            "Academic risk result is pending because there are not enough "
            "attendance sessions yet. The system will produce a reliable risk "
            "prediction after at least 12 attendance sessions."
        )
        recommendation = (
            "Continue collecting attendance and grade data before making an "
            "academic risk decision."
        )

        return {
            "academic_status": academic_status,
            "interpretation": interpretation,
            "recommendation": recommendation,
        }
        
    if prediction == "SAFE":
        academic_status = "Academically Stable"
        interpretation = (
            "The student currently appears academically stable. "
            "Attendance and grade indicators do not show a critical risk pattern."
        )
        recommendation = (
            "Continue regular monitoring and maintain current academic performance."
        )
    elif prediction == "RISK":
        academic_status = "Needs Monitoring"
        interpretation = (
            "The student shows moderate academic risk. "
            "There may be warning signs in attendance, grades, or performance consistency."
        )
        recommendation = (
            "The instructor should monitor the student closely and provide early academic guidance."
        )
    elif prediction == "HIGH_RISK":
        academic_status = "Needs Support"
        interpretation = (
            "The student appears to be at high academic risk. "
            "Low attendance and/or weak performance may negatively affect course continuity and other courses."
        )
        recommendation = (
            "Immediate academic support is recommended. "
            "The instructor may consider intervention, counseling, or follow-up support."
        )
    else:
        academic_status = "Unknown"
        interpretation = "The model could not produce a prediction."
        recommendation = "Check whether the academic risk model is loaded correctly."

    if selected_course_attendance < required_attendance_percent:
        interpretation += " Attendance in the selected course is below the required threshold."

    if selected_course_avg_grade is not None and selected_course_avg_grade < 50:
        interpretation += " The course grade indicator is also weak."

    if recent_attendance_trend == "DECLINING":
        interpretation += " Recent attendance trend is declining."

    if recent_grade_trend == "DECLINING":
        interpretation += " Recent grade trend is declining."

    return {
        "academic_status": academic_status,
        "interpretation": interpretation,
        "recommendation": recommendation,
    }

def is_time_range_valid(start_time_str: str, end_time_str: str) -> bool:
    return start_time_str < end_time_str


def daterange(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def appointment_conflict_exists(
    db: Session,
    teacher_id: int,
    appointment_start: datetime,
    excluded_appointment_id: Optional[int] = None,
) -> bool:
    query = db.query(OfficeHourAppointment).filter(
        OfficeHourAppointment.teacher_id == teacher_id,
        OfficeHourAppointment.appointment_start == appointment_start,
        OfficeHourAppointment.status.in_(["pending", "approved"]),
    )
    if excluded_appointment_id is not None:
        query = query.filter(OfficeHourAppointment.id != excluded_appointment_id)

    return db.query(query.exists()).scalar()


def generate_slots_for_rule(
    db: Session,
    rule: TeacherOfficeHourRule,
    range_start: date,
    range_end: date,
):
    term_start = parse_date_string(rule.term_start_date, "term_start_date")
    term_end = parse_date_string(rule.term_end_date, "term_end_date")

    actual_start = max(term_start, range_start)
    actual_end = min(term_end, range_end)

    if actual_start > actual_end:
        return []

    rule_day = DAY_NAME_TO_WEEKDAY[rule.day_of_week]
    start_t = parse_time_string(rule.start_time, "start_time")
    end_t = parse_time_string(rule.end_time, "end_time")

    slots = []
    for current_date in daterange(actual_start, actual_end):
        if current_date.weekday() != rule_day:
            continue

        slot_start = combine_date_time(current_date, start_t)
        rule_end_dt = combine_date_time(current_date, end_t)

        while slot_start + timedelta(minutes=rule.slot_duration_minutes) <= rule_end_dt:
            slot_end = slot_start + timedelta(minutes=rule.slot_duration_minutes)

            booked = db.query(OfficeHourAppointment).filter(
                OfficeHourAppointment.teacher_id == rule.teacher_id,
                OfficeHourAppointment.appointment_start == slot_start,
                OfficeHourAppointment.status.in_(["pending", "approved"]),
                OfficeHourAppointment.appointment_end >= datetime.utcnow(),
            ).first()

            slots.append(
                {
                    "rule_id": rule.id,
                    "teacher_id": rule.teacher_id,
                    "date": current_date.isoformat(),
                    "start": slot_start.isoformat(),
                    "end": slot_end.isoformat(),
                    "location": rule.location,
                    "meeting_type": rule.meeting_type,
                    "approval_required": rule.approval_required,
                    "available": booked is None,
                    "status": "available" if booked is None else "booked",
                }
            )
            slot_start = slot_end

    return slots


def validate_appointment_with_rule(
    rule: TeacherOfficeHourRule,
    appointment_start: datetime,
) -> datetime:
    term_start = parse_date_string(rule.term_start_date, "term_start_date")
    term_end = parse_date_string(rule.term_end_date, "term_end_date")

    if not (term_start <= appointment_start.date() <= term_end):
        raise HTTPException(status_code=400, detail="Appointment date is outside the rule term range")

    if appointment_start.weekday() != DAY_NAME_TO_WEEKDAY[rule.day_of_week]:
        raise HTTPException(status_code=400, detail="Appointment day does not match the selected rule")

    start_t = parse_time_string(rule.start_time, "start_time")
    end_t = parse_time_string(rule.end_time, "end_time")

    rule_start_dt = combine_date_time(appointment_start.date(), start_t)
    rule_end_dt = combine_date_time(appointment_start.date(), end_t)
    appointment_end = appointment_start + timedelta(minutes=rule.slot_duration_minutes)

    if appointment_start < rule_start_dt or appointment_end > rule_end_dt:
        raise HTTPException(status_code=400, detail="Appointment time is outside the teacher office hour range")

    diff_minutes = int((appointment_start - rule_start_dt).total_seconds() // 60)
    if diff_minutes % rule.slot_duration_minutes != 0:
        raise HTTPException(
            status_code=400,
            detail="Appointment start must match the rule slot interval",
        )

    return appointment_end

def calculate_course_risk_status(
    selected_course_attendance: float,
    selected_course_avg_grade: float | None,
    required_attendance_percent: int,
) -> dict:
    attendance_problem = selected_course_attendance < required_attendance_percent

    grade_problem = (
        selected_course_avg_grade is not None
        and selected_course_avg_grade < 50
    )

    grade_missing = selected_course_avg_grade is None

    if attendance_problem and grade_problem:
        return {
            "status": "COURSE_HIGH_RISK",
            "label": "Course High Risk",
            "reason": "Attendance is below the required limit and the course grade is low.",
            "academic_status": "Course Needs Support",
            "recommendation": "The instructor should contact the student about both attendance and assignment performance for this course.",
        }

    if attendance_problem:
        return {
            "status": "COURSE_ATTENDANCE_RISK",
            "label": "Attendance Risk",
            "reason": "Attendance is below the required limit for this course.",
            "academic_status": "Attendance Support Needed",
            "recommendation": "The instructor should warn the student about attendance and check whether missed sessions need correction.",
        }

    if grade_problem:
        return {
            "status": "COURSE_GRADE_RISK",
            "label": "Grade Risk",
            "reason": "The course grade is below the expected success level.",
            "academic_status": "Grade Support Needed",
            "recommendation": "The instructor should review the student's assignment performance and provide academic feedback for this course.",
        }

    if grade_missing:
        return {
            "status": "COURSE_MONITORING",
            "label": "Monitoring",
            "reason": "Attendance is acceptable, but there is not enough graded assignment data yet.",
            "academic_status": "Monitoring",
            "recommendation": "No immediate course intervention is required. The instructor can monitor the student after assignments are graded.",
        }

    return {
        "status": "COURSE_SAFE",
        "label": "Course Safe",
        "reason": "Attendance and grade indicators are acceptable for this course.",
        "academic_status": "Course Safe",
        "recommendation": "No course-specific intervention is required for this student.",
    }

def predict_academic_risk(
    selected_course_attendance: float,
    selected_course_avg_grade: float | None,
    other_courses_avg_attendance: float,
    other_courses_avg_grade: float,
    failed_courses_count: int,
    courses_below_attendance_threshold: int,
) -> dict:
    if academic_risk_model is None:
        return {
            "prediction": None,
            "note": "Academic risk model is not loaded",
        }

    grade_value = selected_course_avg_grade if selected_course_avg_grade is not None else 50.0

    features = pd.DataFrame([{
    "selected_course_attendance": selected_course_attendance,
    "selected_course_avg_grade": grade_value,
    "other_courses_avg_attendance": other_courses_avg_attendance,
    "other_courses_avg_grade": other_courses_avg_grade,
    "failed_courses_count": failed_courses_count,
    "courses_below_attendance_threshold": courses_below_attendance_threshold,
}])

    prediction = academic_risk_model.predict(features)[0]

    probabilities = None
    if hasattr(academic_risk_model, "predict_proba"):
        probs = academic_risk_model.predict_proba(features)[0]
        probabilities = {
            cls: round(float(prob), 4)
            for cls, prob in zip(academic_risk_model.classes_, probs)
        }

    return {
        "prediction": prediction,
        "probabilities": probabilities,
    }

def build_student_academic_report_payload(
    db: Session,
    student_id: int,
    course_id: int,
) -> dict:
    student = get_user_or_404(db, student_id)
    if student.role != "student":
        raise HTTPException(status_code=400, detail="Selected user is not a student")

    enrollment = ensure_student_enrolled(db, student_id, course_id)
    course = get_course_or_404(db, course_id)

    attendance = compute_attendance_percent(db, course_id, student_id)
    avg_grade = compute_course_avg_grade(db, course_id, student_id)
    other_metrics = compute_other_courses_metrics(db, student_id, course_id)
    overall_metrics = compute_overall_metrics(db, student_id)
    
    course_risk = calculate_course_risk_status(
    selected_course_attendance=attendance["attendance_percent"],
    selected_course_avg_grade=avg_grade,
    required_attendance_percent=enrollment.required_attendance_percent,
)

    recent_attendance_trend = compute_recent_attendance_trend(db, course_id, student_id)
    recent_grade_trend = compute_recent_grade_trend(db, course_id, student_id)

    if attendance["total_sessions"] <= MIN_ATTENDANCE_SESSIONS_FOR_RISK:
         risk_result = {
              "prediction": "PENDING",
              "probabilities": None,
    }
    else:
        risk_result = predict_academic_risk(
        selected_course_attendance=attendance["attendance_percent"],
        selected_course_avg_grade=avg_grade,
        other_courses_avg_attendance=other_metrics["other_courses_avg_attendance"],
        other_courses_avg_grade=other_metrics["other_courses_avg_grade"],
        failed_courses_count=other_metrics["failed_courses_count"],
        courses_below_attendance_threshold=other_metrics["courses_below_attendance_threshold"],
    )

    explanation = build_academic_report_interpretation(
        prediction=risk_result["prediction"],
        selected_course_attendance=attendance["attendance_percent"],
        selected_course_avg_grade=avg_grade,
        required_attendance_percent=enrollment.required_attendance_percent,
        recent_attendance_trend=recent_attendance_trend,
        recent_grade_trend=recent_grade_trend,
    )

    section_name = None
    if enrollment.section_id:
        section = db.query(Section).filter(Section.id == enrollment.section_id).first()
        section_name = section.name if section else None

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "student_email": student.email,
        "course_id": course.id,
        "course_title": course.title,
        "section_id": enrollment.section_id,
        "section_name": section_name,
        "selected_course_metrics": {
            "attendance": attendance,
            "avg_assignment_grade": avg_grade,
            "required_attendance_percent": enrollment.required_attendance_percent,
            "recent_attendance_trend": recent_attendance_trend,
            "recent_grade_trend": recent_grade_trend,
        },
        "other_courses_metrics": other_metrics,
"overall_metrics": overall_metrics,

"course_risk_status": course_risk["status"],
"course_risk_label": course_risk["label"],
"course_risk_reason": course_risk["reason"],
"course_academic_status": course_risk["academic_status"],
"course_recommendation": course_risk["recommendation"],

"overall_model_prediction": risk_result["prediction"],
"overall_prediction_probabilities": risk_result["probabilities"],
"overall_academic_status": explanation["academic_status"],
"overall_interpretation": explanation["interpretation"],
"overall_recommendation": explanation["recommendation"],

"model_prediction": risk_result["prediction"],
"prediction_probabilities": risk_result["probabilities"],
"academic_status": explanation["academic_status"],
"interpretation": explanation["interpretation"],
"recommendation": explanation["recommendation"],
    }

@app.post("/predict-academic-risk")
def predict_academic_risk_endpoint(data: AcademicRiskPredictionRequest):
    result = predict_academic_risk(
        selected_course_attendance=data.selected_course_attendance,
        selected_course_avg_grade=data.selected_course_avg_grade,
        other_courses_avg_attendance=data.other_courses_avg_attendance,
        other_courses_avg_grade=data.other_courses_avg_grade,
        failed_courses_count=data.failed_courses_count,
        courses_below_attendance_threshold=data.courses_below_attendance_threshold,
    )

    return {
        "input": {
            "selected_course_attendance": data.selected_course_attendance,
            "selected_course_avg_grade": data.selected_course_avg_grade,
            "other_courses_avg_attendance": data.other_courses_avg_attendance,
            "other_courses_avg_grade": data.other_courses_avg_grade,
            "failed_courses_count": data.failed_courses_count,
            "courses_below_attendance_threshold": data.courses_below_attendance_threshold,
        },
        "risk_result": result,
    }

@app.post("/login", response_model=LoginResponse)
def login(user: UserLogin, db: Session = Depends(get_db)):
    email = normalize_email(user.email)
    password = normalize_text(user.password)

    db_user = db.query(User).filter(User.email == email).first()
    if not db_user or not pwd_context.verify(password, db_user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(db, db_user.id)

    return {
        "access_token": token.token,
        "token_type": "bearer",
        "expires_at": token.expires_at.isoformat(),
        "user": {
            "id": db_user.id,
            "full_name": db_user.full_name,
            "email": db_user.email,
            "role": db_user.role,
        },
    }


@app.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if credentials and credentials.credentials:
        revoke_token(db, credentials.credentials)

    return {"message": "Logged out successfully", "user_id": current_user.id}


@app.get("/me", response_model=MeResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@app.get("/settings/overview")
def get_settings_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notifications = []
    my_work = []
    summary = {
        "courses_count": 0,
        "pending_appointments": 0,
        "submitted_assignments": 0,
        "graded_assignments": 0,
        "not_submitted_assignments": 0,
        "ungraded_submissions": 0,
    }

    if current_user.role == "student":
        enrollments = db.query(Enrollment).filter(
            Enrollment.student_id == current_user.id
        ).all()

        course_ids = [enrollment.course_id for enrollment in enrollments]
        summary["courses_count"] = len(course_ids)

        courses = db.query(Course).filter(Course.id.in_(course_ids)).all() if course_ids else []
        course_map = {course.id: course for course in courses}

        assignments = (
            db.query(Assignment)
            .filter(Assignment.course_id.in_(course_ids))
            .order_by(Assignment.created_at.desc())
            .all()
            if course_ids
            else []
        )

        assignment_ids = [assignment.id for assignment in assignments]

        submissions = (
            db.query(Submission)
            .filter(
                Submission.student_id == current_user.id,
                Submission.assignment_id.in_(assignment_ids),
            )
            .all()
            if assignment_ids
            else []
        )

        submission_map = {
            submission.assignment_id: submission for submission in submissions
        }

        for assignment in assignments:
            submission = submission_map.get(assignment.id)
            course = course_map.get(assignment.course_id)

            if submission:
                summary["submitted_assignments"] += 1

                if submission.grade is not None:
                    summary["graded_assignments"] += 1
                    notifications.append({
                        "type": "grade",
                        "title": "Assignment graded",
                        "message": f"{assignment.title} has been graded.",
                        "course_title": course.title if course else "-",
                        "created_at": submission.graded_at.isoformat() if submission.graded_at else submission.submitted_at.isoformat(),
                    })
            else:
                summary["not_submitted_assignments"] += 1
                notifications.append({
                    "type": "assignment",
                    "title": "Pending assignment",
                    "message": f"You have not submitted {assignment.title} yet.",
                    "course_title": course.title if course else "-",
                    "created_at": assignment.created_at.isoformat(),
                })

            my_work.append({
                "assignment_id": assignment.id,
                "assignment_title": assignment.title,
                "course_id": assignment.course_id,
                "course_title": course.title if course else "-",
                "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
                "max_points": assignment.max_points,
                "submitted": submission is not None,
                "submitted_at": submission.submitted_at.isoformat() if submission else None,
                "grade": submission.grade if submission else None,
                "graded_at": submission.graded_at.isoformat() if submission and submission.graded_at else None,
                "file_name": submission.file_name if submission else None,
                "file_url": submission.file_url if submission else None,
            })

        appointments = db.query(OfficeHourAppointment).filter(
            OfficeHourAppointment.student_id == current_user.id,
            OfficeHourAppointment.status.in_(["pending", "approved"]),
        ).order_by(OfficeHourAppointment.appointment_start.asc()).all()
        
        refresh_appointments_statuses(db, appointments)

        appointments = [
           appointment for appointment in appointments
           if appointment.status in ["pending", "approved"]
        ]

        summary["pending_appointments"] = len(
            [appointment for appointment in appointments if appointment.status == "pending"]
        )

        teacher_ids = [appointment.teacher_id for appointment in appointments]
        teachers = db.query(User).filter(User.id.in_(teacher_ids)).all() if teacher_ids else []
        teacher_map = {teacher.id: teacher for teacher in teachers}

        for appointment in appointments:
            teacher = teacher_map.get(appointment.teacher_id)

            notifications.append({
                "type": "appointment",
                "title": "Appointment update",
                "message": f"Your appointment with {teacher.full_name if teacher else 'teacher'} is {appointment.status}.",
                "appointment_start": appointment.appointment_start.isoformat(),
                "status": appointment.status,
                "created_at": appointment.created_at.isoformat(),
            })

    elif current_user.role == "teacher":
        courses = db.query(Course).filter(
            Course.teacher_id == current_user.id
        ).all()

        course_ids = [course.id for course in courses]
        summary["courses_count"] = len(course_ids)

        pending_appointments = db.query(OfficeHourAppointment).filter(
            OfficeHourAppointment.teacher_id == current_user.id,
            OfficeHourAppointment.status == "pending",
        ).order_by(OfficeHourAppointment.created_at.desc()).all()
        
        refresh_appointments_statuses(db, pending_appointments)

        pending_appointments = [
            appointment for appointment in pending_appointments
            if appointment.status == "pending"
        ]

        summary["pending_appointments"] = len(pending_appointments)

        student_ids = [appointment.student_id for appointment in pending_appointments]
        students = db.query(User).filter(User.id.in_(student_ids)).all() if student_ids else []
        student_map = {student.id: student for student in students}

        for appointment in pending_appointments:
            student = student_map.get(appointment.student_id)

            notifications.append({
                "type": "appointment",
                "title": "Pending appointment request",
                "message": f"{student.full_name if student else 'A student'} requested an appointment.",
                "appointment_start": appointment.appointment_start.isoformat(),
                "status": appointment.status,
                "created_at": appointment.created_at.isoformat(),
            })

        assignments = (
            db.query(Assignment)
            .filter(Assignment.course_id.in_(course_ids))
            .all()
            if course_ids
            else []
        )

        assignment_ids = [assignment.id for assignment in assignments]
        assignment_map = {assignment.id: assignment for assignment in assignments}
        course_map = {course.id: course for course in courses}

        ungraded_submissions = (
            db.query(Submission)
            .filter(
                Submission.assignment_id.in_(assignment_ids),
                Submission.grade.is_(None),
            )
            .order_by(Submission.submitted_at.desc())
            .all()
            if assignment_ids
            else []
        )

        summary["ungraded_submissions"] = len(ungraded_submissions)

        submission_student_ids = [submission.student_id for submission in ungraded_submissions]
        submission_students = (
            db.query(User).filter(User.id.in_(submission_student_ids)).all()
            if submission_student_ids
            else []
        )
        submission_student_map = {student.id: student for student in submission_students}

        for submission in ungraded_submissions:
            assignment = assignment_map.get(submission.assignment_id)
            course = course_map.get(assignment.course_id) if assignment else None
            student = submission_student_map.get(submission.student_id)

            notifications.append({
                "type": "submission",
                "title": "Submission waiting for grade",
                "message": f"{student.full_name if student else 'A student'} submitted {assignment.title if assignment else 'an assignment'}.",
                "course_title": course.title if course else "-",
                "created_at": submission.submitted_at.isoformat(),
            })

    notifications = sorted(
        notifications,
        key=lambda item: item.get("created_at") or "",
        reverse=True,
    )

    return {
        "profile": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "role": current_user.role,
        },
        "summary": summary,
        "notifications": notifications[:12],
        "my_work": my_work[:30],
    }


@app.post("/settings/change-password")
def change_password(
    data: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_password = normalize_text(data.current_password)
    new_password = normalize_text(data.new_password)

    if not pwd_context.verify(current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    if current_password == new_password:
        raise HTTPException(status_code=400, detail="New password must be different")

    current_user.password_hash = pwd_context.hash(new_password)
    db.commit()

    return {"message": "Password changed successfully"}


@app.get("/teachers")
def list_teachers(db: Session = Depends(get_db)):
    teachers = db.query(User).filter(User.role == "teacher").order_by(User.full_name.asc()).all()
    return [
        {
            "teacher_id": t.id,
            "full_name": t.full_name,
            "email": t.email,
        }
        for t in teachers
    ]


@app.post("/office-hours/rules")
def create_office_hour_rule(
    data: TeacherOfficeHourRuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    day_of_week = normalize_text(data.day_of_week)
    start_time = normalize_text(data.start_time)
    end_time = normalize_text(data.end_time)
    term_name = normalize_text(data.term_name)
    location = normalize_text(data.location)
    meeting_type = validate_meeting_type(data.meeting_type)

    validate_day_of_week(day_of_week)
    validate_time_string(start_time, "start_time")
    validate_time_string(end_time, "end_time")

    if not is_time_range_valid(start_time, end_time):
        raise HTTPException(status_code=400, detail="end_time must be later than start_time")

    term_start = parse_date_string(data.term_start_date, "term_start_date")
    term_end = parse_date_string(data.term_end_date, "term_end_date")
    if term_start > term_end:
        raise HTTPException(status_code=400, detail="term_end_date must be later than or equal to term_start_date")

    rule = TeacherOfficeHourRule(
        teacher_id=current_user.id,
        term_name=term_name,
        term_start_date=term_start.isoformat(),
        term_end_date=term_end.isoformat(),
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        slot_duration_minutes=data.slot_duration_minutes,
        location=location,
        meeting_type=meeting_type,
        approval_required=data.approval_required,
        is_active=data.is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)

    return {
        "message": "Office hour rule created",
        "rule_id": rule.id,
        "teacher_id": rule.teacher_id,
    }


@app.get("/teachers/{teacher_id}/office-hours/rules")
def list_teacher_office_hour_rules(
    teacher_id: int,
    db: Session = Depends(get_db),
):
    teacher = get_user_or_404(db, teacher_id)
    if teacher.role != "teacher":
        raise HTTPException(status_code=400, detail="Selected user is not a teacher")

    rules = db.query(TeacherOfficeHourRule).filter(
        TeacherOfficeHourRule.teacher_id == teacher_id,
        TeacherOfficeHourRule.is_active == True,
    ).order_by(
        TeacherOfficeHourRule.day_of_week.asc(),
        TeacherOfficeHourRule.start_time.asc(),
    ).all()

    return [
        {
            "rule_id": r.id,
            "teacher_id": r.teacher_id,
            "term_name": r.term_name,
            "term_start_date": r.term_start_date,
            "term_end_date": r.term_end_date,
            "day_of_week": r.day_of_week,
            "start_time": r.start_time,
            "end_time": r.end_time,
            "slot_duration_minutes": r.slot_duration_minutes,
            "location": r.location,
            "meeting_type": r.meeting_type,
            "approval_required": r.approval_required,
            "is_active": r.is_active,
        }
        for r in rules
    ]


@app.get("/teachers/{teacher_id}/appointment-slots")
def list_teacher_appointment_slots(
    teacher_id: int,
    start_date: str = Query(..., description="YYYY-MM-DD"),
    end_date: str = Query(..., description="YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    teacher = get_user_or_404(db, teacher_id)
    if teacher.role != "teacher":
        raise HTTPException(status_code=400, detail="Selected user is not a teacher")

    range_start = parse_date_string(start_date, "start_date")
    range_end = parse_date_string(end_date, "end_date")
    if range_start > range_end:
        raise HTTPException(status_code=400, detail="end_date must be later than or equal to start_date")

    rules = db.query(TeacherOfficeHourRule).filter(
        TeacherOfficeHourRule.teacher_id == teacher_id,
        TeacherOfficeHourRule.is_active == True,
    ).all()

    all_slots = []
    for rule in rules:
        all_slots.extend(generate_slots_for_rule(db, rule, range_start, range_end))

    all_slots.sort(key=lambda x: x["start"])
    return {
        "teacher_id": teacher.id,
        "teacher_name": teacher.full_name,
        "start_date": range_start.isoformat(),
        "end_date": range_end.isoformat(),
        "slots": all_slots,
    }

@app.post("/appointments")
def create_appointment_request(
    data: OfficeHourAppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")

    rule = get_rule_or_404(db, data.rule_id)

    teacher = get_user_or_404(db, rule.teacher_id)
    if teacher.role != "teacher":
        raise HTTPException(status_code=400, detail="Rule teacher is invalid")

    if not rule.is_active:
        raise HTTPException(status_code=400, detail="Selected office hour rule is inactive")

    appointment_start = parse_datetime_string(
        data.appointment_start_iso,
        "appointment_start_iso"
    )

    appointment_end = validate_appointment_with_rule(rule, appointment_start)

    if appointment_start < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Cannot request an appointment in the past")

    if appointment_conflict_exists(db, rule.teacher_id, appointment_start):
        raise HTTPException(status_code=400, detail="This slot is no longer available")

    purpose = normalize_text(data.purpose)
    if not purpose:
        raise HTTPException(status_code=400, detail="purpose cannot be empty")

    reusable_appointment = db.query(OfficeHourAppointment).filter(
        OfficeHourAppointment.teacher_id == rule.teacher_id,
        OfficeHourAppointment.appointment_start == appointment_start,
        OfficeHourAppointment.status.in_(["cancelled", "rejected"]),
    ).first()

    if reusable_appointment:
        reusable_appointment.rule_id = rule.id
        reusable_appointment.student_id = current_user.id
        reusable_appointment.appointment_end = appointment_end
        reusable_appointment.purpose = purpose
        reusable_appointment.status = "pending" if rule.approval_required else "approved"
        reusable_appointment.teacher_response_note = None
        reusable_appointment.created_at = datetime.utcnow()
        reusable_appointment.reviewed_at = None

        db.commit()
        db.refresh(reusable_appointment)

        return {
            "message": "Appointment request created",
            "appointment_id": reusable_appointment.id,
            "status": reusable_appointment.status,
            "teacher_id": reusable_appointment.teacher_id,
            "student_id": reusable_appointment.student_id,
            "appointment_start": reusable_appointment.appointment_start.isoformat(),
            "appointment_end": reusable_appointment.appointment_end.isoformat(),
        }

    new_appointment = OfficeHourAppointment(
        rule_id=rule.id,
        teacher_id=rule.teacher_id,
        student_id=current_user.id,
        appointment_start=appointment_start,
        appointment_end=appointment_end,
        purpose=purpose,
        status="pending" if rule.approval_required else "approved",
        teacher_response_note=None,
        created_at=datetime.utcnow(),
        reviewed_at=None,
    )

    db.add(new_appointment)
    db.commit()
    db.refresh(new_appointment)

    return {
        "message": "Appointment request created",
        "appointment_id": new_appointment.id,
        "status": new_appointment.status,
        "teacher_id": new_appointment.teacher_id,
        "student_id": new_appointment.student_id,
        "appointment_start": new_appointment.appointment_start.isoformat(),
        "appointment_end": new_appointment.appointment_end.isoformat(),
    }


@app.post("/appointments/{appointment_id}/cancel")
def cancel_appointment(
    appointment_id: int,
    data: AppointmentCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    appointment = get_appointment_or_404(db, appointment_id)

    if current_user.role == "student":
        if appointment.student_id != current_user.id:
            raise HTTPException(status_code=403, detail="You can only cancel your own appointment")
    elif current_user.role == "teacher":
        if appointment.teacher_id != current_user.id:
            raise HTTPException(status_code=403, detail="You can only cancel your own appointment")
    else:
        raise HTTPException(status_code=403, detail="Unsupported role")
    
    refresh_appointment_status(appointment)

    if appointment.status in ["completed", "expired"]:
        db.commit()
        raise HTTPException(status_code=400, detail="Past appointments cannot be cancelled")
    if appointment.status not in ["pending", "approved"]:
        raise HTTPException(status_code=400, detail="Only pending or approved appointments can be cancelled")

    appointment.status = "cancelled"
    appointment.teacher_response_note = normalize_text(data.cancel_note) or "Appointment cancelled."
    appointment.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(appointment)

    return {
        "message": "Appointment cancelled",
        "appointment_id": appointment.id,
        "status": appointment.status,
    }

@app.get("/teacher/appointments")
def list_teacher_appointments(
    status_filter: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    query = db.query(OfficeHourAppointment).filter(
        OfficeHourAppointment.teacher_id == current_user.id
    )

    if status_filter:
        status_value = normalize_text(status_filter).lower()
        if status_value not in VALID_APPOINTMENT_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid status_filter")
        query = query.filter(OfficeHourAppointment.status == status_value)

    appointments = query.order_by(OfficeHourAppointment.appointment_start.asc()).all()
    refresh_appointments_statuses(db, appointments)

    student_ids = [a.student_id for a in appointments]
    students = db.query(User).filter(User.id.in_(student_ids)).all() if student_ids else []
    student_map = {s.id: s for s in students}

    return [
        {
            "appointment_id": a.id,
            "rule_id": a.rule_id,
            "teacher_id": a.teacher_id,
            "student_id": a.student_id,
            "student_name": student_map[a.student_id].full_name if a.student_id in student_map else None,
            "student_email": student_map[a.student_id].email if a.student_id in student_map else None,
            "appointment_start": a.appointment_start.isoformat(),
            "appointment_end": a.appointment_end.isoformat(),
            "purpose": a.purpose,
            "status": a.status,
            "teacher_response_note": a.teacher_response_note,
            "created_at": a.created_at.isoformat(),
            "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
        }
        for a in appointments
    ]


@app.post("/appointments/{appointment_id}/decision")
def decide_appointment_request(
    appointment_id: int,
    data: AppointmentDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    appointment = get_appointment_or_404(db, appointment_id)
    if appointment.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this appointment")
    
    refresh_appointment_status(appointment)

    if appointment.status == "expired":
       db.commit()
       raise HTTPException(status_code=400, detail="Past pending appointments are expired")
   
    if appointment.status != "pending":
        raise HTTPException(status_code=400, detail="Only pending appointments can be decided")

    action = validate_appointment_action(data.action)
    teacher_response_note = normalize_text(data.teacher_response_note)

    if action == "approve":
        if appointment_conflict_exists(
            db,
            appointment.teacher_id,
            appointment.appointment_start,
            excluded_appointment_id=appointment.id,
        ):
            raise HTTPException(status_code=400, detail="This slot has already been taken")

        appointment.status = "approved"
    else:
        appointment.status = "rejected"

    appointment.teacher_response_note = teacher_response_note
    appointment.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(appointment)

    return {
        "message": "Appointment updated",
        "appointment_id": appointment.id,
        "status": appointment.status,
        "reviewed_at": appointment.reviewed_at.isoformat() if appointment.reviewed_at else None,
    }


@app.get("/student/appointments")
def list_student_appointments(
    status_filter: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")

    query = db.query(OfficeHourAppointment).filter(
        OfficeHourAppointment.student_id == current_user.id
    )

    if status_filter:
        status_value = normalize_text(status_filter).lower()
        if status_value not in VALID_APPOINTMENT_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid status_filter")
        query = query.filter(OfficeHourAppointment.status == status_value)

    appointments = query.order_by(OfficeHourAppointment.appointment_start.asc()).all()
    refresh_appointments_statuses(db, appointments)

    teacher_ids = [a.teacher_id for a in appointments]
    teachers = db.query(User).filter(User.id.in_(teacher_ids)).all() if teacher_ids else []
    teacher_map = {t.id: t for t in teachers}

    return [
        {
            "appointment_id": a.id,
            "rule_id": a.rule_id,
            "teacher_id": a.teacher_id,
            "teacher_name": teacher_map[a.teacher_id].full_name if a.teacher_id in teacher_map else None,
            "teacher_email": teacher_map[a.teacher_id].email if a.teacher_id in teacher_map else None,
            "appointment_start": a.appointment_start.isoformat(),
            "appointment_end": a.appointment_end.isoformat(),
            "purpose": a.purpose,
            "status": a.status,
            "teacher_response_note": a.teacher_response_note,
            "created_at": a.created_at.isoformat(),
            "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
        }
        for a in appointments
    ]


@app.get("/courses/{course_id}/sections")
def list_sections(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_user_can_access_course(db, current_user, course)

    secs = db.query(Section).filter(Section.course_id == course_id).order_by(Section.id.asc()).all()
    return [{"section_id": s.id, "name": s.name} for s in secs]


@app.get("/teacher/courses")
def teacher_courses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    courses = db.query(Course).filter(Course.teacher_id == current_user.id).order_by(Course.id.desc()).all()
    return [
        {
            "course_id": c.id,
            "title": c.title,
        }
        for c in courses
    ]


@app.get("/student/courses")
def student_courses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")

    enrollments = db.query(Enrollment).filter(Enrollment.student_id == current_user.id).all()
    if not enrollments:
        return []

    course_ids = [e.course_id for e in enrollments]
    courses = db.query(Course).filter(Course.id.in_(course_ids)).order_by(Course.id.desc()).all()

    sec_ids = [e.section_id for e in enrollments if e.section_id is not None]
    sections = db.query(Section).filter(Section.id.in_(sec_ids)).all() if sec_ids else []
    sec_map = {s.id: s.name for s in sections}
    enrollment_map = {
    e.course_id: {
        "section_id": e.section_id,
        "required_attendance_percent": e.required_attendance_percent,
    }
    for e in enrollments
}

    return [
    {
        "course_id": c.id,
        "title": c.title,
        "teacher_id": c.teacher_id,
        "section_id": enrollment_map.get(c.id, {}).get("section_id"),
        "required_attendance_percent": enrollment_map.get(c.id, {}).get("required_attendance_percent"),
        "section_name": sec_map.get(enrollment_map.get(c.id, {}).get("section_id"))
        if enrollment_map.get(c.id, {}).get("section_id") else None,
    }
    for c in courses
]


@app.get("/courses/{course_id}/students")
def course_students(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_teacher_owns_course(current_user, course)

    enrollments = db.query(Enrollment).filter(Enrollment.course_id == course_id).all()
    student_ids = [e.student_id for e in enrollments]
    if not student_ids:
        return []

    students = db.query(User).filter(User.id.in_(student_ids)).order_by(User.id.asc()).all()

    sec_ids = [e.section_id for e in enrollments if e.section_id is not None]
    sections = db.query(Section).filter(Section.id.in_(sec_ids)).all() if sec_ids else []
    sec_map = {s.id: s.name for s in sections}
    enrollment_section = {e.student_id: e.section_id for e in enrollments}

    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "section_id": enrollment_section.get(u.id),
            "section_name": sec_map.get(enrollment_section.get(u.id)) if enrollment_section.get(u.id) else None,
        }
        for u in students
    ]
@app.get("/courses/{course_id}/people")
def course_people(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_user_can_access_course(db, current_user, course)

    teacher = get_user_or_404(db, course.teacher_id)

    enrollments = db.query(Enrollment).filter(
        Enrollment.course_id == course_id
    ).all()

    student_ids = [e.student_id for e in enrollments]

    students = (
        db.query(User)
        .filter(User.id.in_(student_ids))
        .order_by(User.full_name.asc())
        .all()
        if student_ids
        else []
    )

    section_ids = [
        e.section_id for e in enrollments if e.section_id is not None
    ]

    sections = (
        db.query(Section).filter(Section.id.in_(section_ids)).all()
        if section_ids
        else []
    )

    section_map = {s.id: s.name for s in sections}
    enrollment_map = {
        e.student_id: {
            "section_id": e.section_id,
            "section_name": section_map.get(e.section_id),
        }
        for e in enrollments
    }

    return {
        "course_id": course.id,
        "course_title": course.title,
        "teacher": {
            "id": teacher.id,
            "full_name": teacher.full_name,
            "email": teacher.email,
            "role": teacher.role,
        },
        "students": [
            {
                "id": student.id,
                "full_name": student.full_name,
                "email": student.email,
                "role": student.role,
                "section_id": enrollment_map.get(student.id, {}).get("section_id"),
                "section_name": enrollment_map.get(student.id, {}).get("section_name"),
            }
            for student in students
        ],
    }

@app.post("/attendance/start")
def start_attendance(
    data: StartAttendanceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")
    course = get_course_or_404(db, data.course_id)
    ensure_teacher_owns_course(current_user, course)

    validate_lat_lon(data.campus_lat, data.campus_lon)

    active = db.query(AttendanceSession).filter(
        AttendanceSession.course_id == data.course_id,
        AttendanceSession.is_active == True,
    ).first()
    if active:
        active.is_active = False
        db.commit()

    token = secrets.token_urlsafe(16)
    expires_at = datetime.utcnow() + timedelta(seconds=data.duration_seconds)

    session = AttendanceSession(
        course_id=data.course_id,
        teacher_id=current_user.id,
        token=token,
        is_active=True,
        campus_lat=data.campus_lat,
        campus_lon=data.campus_lon,
        allowed_radius_m=data.allowed_radius_m,
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return {
        "message": "Attendance started",
        "session_id": session.id,
        "token": session.token,
        "expires_at": session.expires_at.isoformat(),
        "allowed_radius_m": session.allowed_radius_m,
        "campus_lat": session.campus_lat,
        "campus_lon": session.campus_lon,
    }


@app.post("/attendance/refresh")
def refresh_attendance_token(
    data: RefreshAttendanceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    session = get_attendance_session_or_404(db, data.session_id)
    if not session.is_active:
        raise HTTPException(status_code=400, detail="Session is inactive")
    if session.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Teacher does not own this session")

    session.token = secrets.token_urlsafe(16)
    session.expires_at = datetime.utcnow() + timedelta(seconds=data.extend_seconds)

    db.commit()
    db.refresh(session)

    return {
        "message": "Token refreshed",
        "session_id": session.id,
        "token": session.token,
        "expires_at": session.expires_at.isoformat(),
    }


@app.post("/attendance/mark")
def mark_attendance(
    data: MarkAttendanceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")
    validate_lat_lon(data.lat, data.lon)

    token = normalize_text(data.token)
    if not token:
        raise HTTPException(status_code=400, detail="token is required")

    session = db.query(AttendanceSession).filter(
        AttendanceSession.token == token,
        AttendanceSession.is_active == True,
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Invalid or inactive token")

    if datetime.utcnow() > session.expires_at:
        session.is_active = False
        db.commit()
        raise HTTPException(status_code=400, detail="Token expired")

    enrollment = ensure_student_enrolled(db, current_user.id, session.course_id)

    existing = db.query(AttendanceRecord).filter(
        AttendanceRecord.session_id == session.id,
        AttendanceRecord.student_id == current_user.id,
    ).first()
    if existing:
        return {
            "message": "Already submitted",
            "status": existing.status,
            "distance_m": existing.distance_m,
        }

    distance = haversine_m(data.lat, data.lon, session.campus_lat, session.campus_lon)
    
    accuracy_margin = data.accuracy_m or 0 
    extra_buffer_m = 100
    effective_radius = session.allowed_radius_m + accuracy_margin + extra_buffer_m
    attendance_status = "present" if distance <= effective_radius else "rejected"

    record = AttendanceRecord(
        session_id=session.id,
        student_id=current_user.id,
        section_id=enrollment.section_id,
        status=attendance_status,
        lat=data.lat,
        lon=data.lon,
        distance_m=round(distance, 2),
    )
    db.add(record)
    db.commit()

    return {
        "message": "Recorded",
        "status": attendance_status,
        "distance_m": round(distance, 2),
    }


@app.post("/attendance/end")
def end_attendance(
    data: EndAttendanceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    session = get_attendance_session_or_404(db, data.session_id)
    if session.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Teacher does not own this session")

    session.is_active = False
    db.commit()

    return {"message": "Attendance session ended", "session_id": session.id}


@app.get("/attendance/{session_id}/report")
def attendance_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = get_attendance_session_or_404(db, session_id)
    if session.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the course owner can view this report")

    enrollments = db.query(Enrollment).filter(Enrollment.course_id == session.course_id).all()
    enrolled_ids = [e.student_id for e in enrollments]

    records = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    attended_set = {r.student_id for r in records}

    sections = db.query(Section).filter(Section.course_id == session.course_id).order_by(Section.id.asc()).all()
    section_breakdown = {}

    for sec in sections:
        sec_student_ids = [e.student_id for e in enrollments if e.section_id == sec.id]
        total = len(sec_student_ids)
        present_count = sum(1 for r in records if r.section_id == sec.id and r.status == "present")
        rejected_count = sum(1 for r in records if r.section_id == sec.id and r.status == "rejected")
        absent_count = sum(1 for sid in sec_student_ids if sid not in attended_set)

        section_breakdown[sec.name] = {
            "total_enrolled": total,
            "present": present_count,
            "rejected": rejected_count,
            "absent": absent_count,
        }

    no_section_students = [e.student_id for e in enrollments if e.section_id is None]
    if no_section_students:
        total = len(no_section_students)
        present_count = sum(1 for r in records if r.section_id is None and r.status == "present")
        rejected_count = sum(1 for r in records if r.section_id is None and r.status == "rejected")
        absent_count = sum(1 for sid in no_section_students if sid not in attended_set)

        section_breakdown["Sectionless"] = {
            "total_enrolled": total,
            "present": present_count,
            "rejected": rejected_count,
            "absent": absent_count,
        }

    total_enrolled = len(enrolled_ids)
    present_total = sum(1 for r in records if r.status == "present")
    rejected_total = sum(1 for r in records if r.status == "rejected")
    absent_total = sum(1 for sid in enrolled_ids if sid not in attended_set)
    pct = (present_total / total_enrolled * 100.0) if total_enrolled > 0 else 0.0

    return {
        "session_id": session.id,
        "course_id": session.course_id,
        "started_at": session.started_at.isoformat(),
        "expires_at": session.expires_at.isoformat(),
        "is_active": session.is_active,
        "total_enrolled": total_enrolled,
        "present_count": present_total,
        "rejected_count": rejected_total,
        "absent_count": absent_total,
        "attendance_percentage": round(pct, 2),
        "section_breakdown": section_breakdown,
    }

@app.get("/courses/{course_id}/attendance-sessions")
def list_course_attendance_sessions(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    course = get_course_or_404(db, course_id)
    ensure_teacher_owns_course(current_user, course)

    sessions = db.query(AttendanceSession).filter(
        AttendanceSession.course_id == course_id,
        AttendanceSession.teacher_id == current_user.id,
    ).order_by(AttendanceSession.started_at.desc()).all()

    return [
        {
            "session_id": session.id,
            "course_id": session.course_id,
            "started_at": session.started_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "is_active": session.is_active,
            "allowed_radius_m": session.allowed_radius_m,
        }
        for session in sessions
    ]

@app.post("/assignments")
def create_assignment(
    course_id: int = Form(...),
    title: str = Form(...),
    description: str = Form(""),
    due_date_iso: Optional[str] = Form(None),
    max_points: int = Form(100),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    course = get_course_or_404(db, course_id)
    ensure_teacher_owns_course(current_user, course)

    if not title.strip():
        raise HTTPException(status_code=400, detail="Assignment title cannot be empty")

    due_date = parse_iso(due_date_iso)
    file_name = None
    file_url = None

    if file:
        saved = save_upload_file(file, ASSIGNMENT_UPLOAD_DIR)
        file_name = saved["file_name"]
        file_url = saved["file_url"]

    assignment = Assignment(
        course_id=course_id,
        teacher_id=current_user.id,
        title=title.strip(),
        description=description.strip(),
        due_date=due_date,
        max_points=max_points,
        file_name=file_name,
        file_url=file_url,
    )

    db.add(assignment)
    db.commit()
    db.refresh(assignment)

    return {
        "message": "Assignment created",
        "assignment_id": assignment.id,
        "file_name": assignment.file_name,
        "file_url": assignment.file_url,
    }

@app.get("/courses/{course_id}/assignments")
def list_assignments(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_user_can_access_course(db, current_user, course)

    assignments = db.query(Assignment).filter(Assignment.course_id == course_id).order_by(Assignment.id.desc()).all()
    return [
        {
            "assignment_id": x.id,
            "title": x.title,
            "description": x.description,
            "due_date": x.due_date.isoformat() if x.due_date else None,
            "max_points": x.max_points,
            "file_name": x.file_name,
            "file_url": x.file_url,
        }
        for x in assignments
    ]


@app.post("/submissions")
def create_submission(
    assignment_id: int = Form(...),
    content: str = Form(""),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")

    assignment = get_assignment_or_404(db, assignment_id)
    ensure_student_enrolled(db, current_user.id, assignment.course_id)

    content = normalize_text(content)

    if not content and not file:
        raise HTTPException(
            status_code=400,
            detail="Please write a submission text or upload a file",
        )

    file_name = None
    file_url = None

    if file:
        saved = save_upload_file(file, SUBMISSION_UPLOAD_DIR)
        file_name = saved["file_name"]
        file_url = saved["file_url"]

    existing = db.query(Submission).filter(
        Submission.assignment_id == assignment_id,
        Submission.student_id == current_user.id,
    ).first()

    if existing:
        existing.content = content
        existing.submitted_at = datetime.utcnow()

        if file:
            existing.file_name = file_name
            existing.file_url = file_url

        db.commit()
        db.refresh(existing)

        return {
            "message": "Submission updated",
            "submission_id": existing.id,
            "file_name": existing.file_name,
            "file_url": existing.file_url,
        }

    submission = Submission(
        assignment_id=assignment_id,
        student_id=current_user.id,
        content=content,
        file_name=file_name,
        file_url=file_url,
    )

    db.add(submission)
    db.commit()
    db.refresh(submission)

    return {
        "message": "Submission created",
        "submission_id": submission.id,
        "file_name": submission.file_name,
        "file_url": submission.file_url,
    }

@app.post("/submissions/grade")
def grade_submission(
    data: GradeSubmissionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    submission = get_submission_or_404(db, data.submission_id)
    assignment = get_assignment_or_404(db, submission.assignment_id)

    if assignment.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Teacher does not own this assignment")

    if data.grade > assignment.max_points:
        raise HTTPException(status_code=400, detail=f"Grade must be between 0 and {assignment.max_points}")

    submission.grade = data.grade
    submission.graded_at = datetime.utcnow()
    submission.graded_by = current_user.id
    db.commit()
    db.refresh(submission)

    return {
        "message": "Graded",
        "submission_id": submission.id,
        "grade": submission.grade,
    }


@app.get("/assignments/{assignment_id}/submissions")
def list_submissions(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    assignment = get_assignment_or_404(db, assignment_id)
    if assignment.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the assignment owner can view submissions")

    submissions = db.query(Submission).filter(
          Submission.assignment_id == assignment_id
    ).order_by(Submission.id.desc()).all()
    
    student_ids = [s.student_id for s in submissions]
    students = db.query(User).filter(User.id.in_(student_ids)).all() if student_ids else []
    student_map = {s.id: s for s in students}
    
    return [
        {
        "submission_id": x.id,
        "student_id": x.student_id,
        "student_name": student_map[x.student_id].full_name if x.student_id in student_map else None,
        "student_email": student_map[x.student_id].email if x.student_id in student_map else None,
        "content": x.content,
        "file_name": x.file_name,
        "file_url": x.file_url,
        "submitted_at": x.submitted_at.isoformat(),
        "grade": x.grade,
        "graded_at": x.graded_at.isoformat() if x.graded_at else None,
        "graded_by": x.graded_by,
        }
        for x in submissions
    ]
    
@app.get("/student/course/{course_id}/my-submissions")
def list_my_course_submissions(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")
    ensure_student_enrolled(db, current_user.id, course_id)

    assignments = db.query(Assignment).filter(
        Assignment.course_id == course_id
    ).order_by(Assignment.created_at.desc()).all()

    assignment_ids = [a.id for a in assignments]

    submissions = db.query(Submission).filter(
        Submission.student_id == current_user.id,
        Submission.assignment_id.in_(assignment_ids),
    ).all() if assignment_ids else []

    submission_map = {s.assignment_id: s for s in submissions}

    return [
        {
            "assignment_id": a.id,
            "title": a.title,
            "max_points": a.max_points,
            "due_date": a.due_date.isoformat() if a.due_date else None,
            "assignment_file_name": a.file_name,
            "assignment_file_url": a.file_url,
            "submitted": a.id in submission_map,
            "submission_id": submission_map[a.id].id if a.id in submission_map else None,
            "submission_content": submission_map[a.id].content if a.id in submission_map else None,
            "submission_file_name": submission_map[a.id].file_name if a.id in submission_map else None,
            "submission_file_url": submission_map[a.id].file_url if a.id in submission_map else None,
            "submitted_at": submission_map[a.id].submitted_at.isoformat() if a.id in submission_map else None,
            "grade": submission_map[a.id].grade if a.id in submission_map else None,
            "graded_at": submission_map[a.id].graded_at.isoformat() if a.id in submission_map and submission_map[a.id].graded_at else None,
        }
        for a in assignments
    ]


@app.get("/student/course/{course_id}/status")
def student_course_status(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")
    enrollment = ensure_student_enrolled(db, current_user.id, course_id)
    course = get_course_or_404(db, course_id)

    attendance = compute_attendance_percent(db, course_id, current_user.id)
    avg_grade = compute_course_avg_grade(db, course_id, current_user.id)

    section_name = None
    if enrollment.section_id:
        section = db.query(Section).filter(Section.id == enrollment.section_id).first()
        section_name = section.name if section else None

    required = enrollment.required_attendance_percent
    eligible_for_final = attendance["attendance_percent"] >= required
    final_status = "ELIGIBLE" if eligible_for_final else "FAILED_DUE_TO_ATTENDANCE"

    other_metrics = compute_other_courses_metrics(
        db=db,
        student_id=current_user.id,
        selected_course_id=course_id,
    )

    academic_risk_result = predict_academic_risk(
        selected_course_attendance=attendance["attendance_percent"],
        selected_course_avg_grade=avg_grade,
        other_courses_avg_attendance=other_metrics["other_courses_avg_attendance"],
        other_courses_avg_grade=other_metrics["other_courses_avg_grade"],
        failed_courses_count=other_metrics["failed_courses_count"],
        courses_below_attendance_threshold=other_metrics["courses_below_attendance_threshold"],
    )

    return {
        "course_id": course.id,
        "course_title": course.title,
        "required_attendance_percent": required,
        "section_id": enrollment.section_id,
        "section_name": section_name,
        "attendance": attendance,
        "avg_assignment_grade": avg_grade,
        "eligible_for_final": eligible_for_final,
        "final_status": final_status,
        "other_courses_metrics": other_metrics,
        "academic_risk_prediction": academic_risk_result["prediction"],
        "academic_risk_probabilities": academic_risk_result["probabilities"],
    }

@app.get("/student/course/{course_id}/academic-report")
def student_course_academic_report(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "student")
    return build_student_academic_report_payload(
        db=db,
        student_id=current_user.id,
        course_id=course_id,
    )
@app.get("/teacher/course/{course_id}/students/{student_id}/academic-report")
def teacher_view_student_academic_report(
    course_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    course = get_course_or_404(db, course_id)
    ensure_teacher_owns_course(current_user, course)

    ensure_student_enrolled(db, student_id, course_id)

    return build_student_academic_report_payload(
        db=db,
        student_id=student_id,
        course_id=course_id,
    )
@app.get("/teacher/course/{course_id}/students/{student_id}/profile")
def teacher_view_student_course_profile(
    course_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    course = get_course_or_404(db, course_id)
    ensure_teacher_owns_course(current_user, course)

    enrollment = ensure_student_enrolled(db, student_id, course_id)
    student = get_user_or_404(db, student_id)

    section_name = None
    if enrollment.section_id:
        section = db.query(Section).filter(Section.id == enrollment.section_id).first()
        section_name = section.name if section else None

    academic_report = build_student_academic_report_payload(
        db=db,
        student_id=student_id,
        course_id=course_id,
    )

    sessions = db.query(AttendanceSession).filter(
        AttendanceSession.course_id == course_id
    ).order_by(AttendanceSession.started_at.desc()).all()

    session_ids = [session.id for session in sessions]

    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.student_id == student_id,
        AttendanceRecord.session_id.in_(session_ids),
    ).all() if session_ids else []

    record_map = {record.session_id: record for record in records}

    attendance_sessions = []

    for session in sessions:
        record = record_map.get(session.id)

        attendance_sessions.append({
            "session_id": session.id,
            "started_at": session.started_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "is_active": session.is_active,
            "status": record.status if record else "absent",
            "distance_m": record.distance_m if record else None,
            "recorded_at": record.created_at.isoformat() if record else None,
        })

    assignments = db.query(Assignment).filter(
        Assignment.course_id == course_id
    ).order_by(Assignment.created_at.desc()).all()

    assignment_ids = [assignment.id for assignment in assignments]

    submissions = db.query(Submission).filter(
        Submission.student_id == student_id,
        Submission.assignment_id.in_(assignment_ids),
    ).all() if assignment_ids else []

    submission_map = {submission.assignment_id: submission for submission in submissions}

    assignment_results = []

    for assignment in assignments:
        submission = submission_map.get(assignment.id)

        assignment_results.append({
            "assignment_id": assignment.id,
            "title": assignment.title,
            "description": assignment.description,
            "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
            "max_points": assignment.max_points,
            "submitted": submission is not None,
            "submission_id": submission.id if submission else None,
            "content": submission.content if submission else None,
            "file_name": submission.file_name if submission else None,
            "file_url": submission.file_url if submission else None,
            "submitted_at": submission.submitted_at.isoformat() if submission else None,
            "grade": submission.grade if submission else None,
            "graded_at": submission.graded_at.isoformat() if submission and submission.graded_at else None,
        })

    return {
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "email": student.email,
            "section_id": enrollment.section_id,
            "section_name": section_name,
            "required_attendance_percent": enrollment.required_attendance_percent,
        },
        "course": {
            "course_id": course.id,
            "course_title": course.title,
        },
        "academic_report": academic_report,
        "attendance_sessions": attendance_sessions,
        "assignment_results": assignment_results,
    }

@app.post("/teacher/attendance/manual-update")
def teacher_manual_attendance_update(
    data: TeacherManualAttendanceUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    if data.status not in ["present", "absent"]:
        raise HTTPException(
            status_code=400,
            detail="status must be either present or absent",
        )

    session = db.query(AttendanceSession).filter(
        AttendanceSession.id == data.session_id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Attendance session not found")

    course = get_course_or_404(db, session.course_id)
    ensure_teacher_owns_course(current_user, course)

    enrollment = ensure_student_enrolled(
        db=db,
        student_id=data.student_id,
        course_id=session.course_id,
    )

    record = db.query(AttendanceRecord).filter(
        AttendanceRecord.session_id == data.session_id,
        AttendanceRecord.student_id == data.student_id,
    ).first()

    if record:
        record.status = data.status
        record.section_id = enrollment.section_id
        record.created_at = datetime.utcnow()
    else:
        record = AttendanceRecord(
            session_id=data.session_id,
            student_id=data.student_id,
            section_id=enrollment.section_id,
            status=data.status,
            lat=None,
            lon=None,
            distance_m=None,
        )
        db.add(record)

    db.commit()
    db.refresh(record)

    return {
        "message": "Attendance updated manually",
        "session_id": data.session_id,
        "student_id": data.student_id,
        "status": record.status,
    }
    
@app.get("/teacher/course/{course_id}/academic-risk-reports")
def teacher_course_academic_risk_reports(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")

    course = get_course_or_404(db, course_id)
    ensure_teacher_owns_course(current_user, course)

    enrollments = db.query(Enrollment).filter(
        Enrollment.course_id == course_id
    ).order_by(Enrollment.student_id.asc()).all()

    reports = []

    for enrollment in enrollments:
        report = build_student_academic_report_payload(
            db=db,
            student_id=enrollment.student_id,
            course_id=course_id,
        )

        reports.append({
    "student_id": report["student_id"],
    "student_name": report["student_name"],
    "student_email": report["student_email"],
    "section_id": report["section_id"],
    "section_name": report["section_name"],
    "attendance_percent": report["selected_course_metrics"]["attendance"]["attendance_percent"],
    "avg_assignment_grade": report["selected_course_metrics"]["avg_assignment_grade"],
    "required_attendance_percent": report["selected_course_metrics"]["required_attendance_percent"],

    "course_risk_status": report["course_risk_status"],
    "course_risk_label": report["course_risk_label"],
    "course_risk_reason": report["course_risk_reason"],
    "course_academic_status": report["course_academic_status"],
    "course_recommendation": report["course_recommendation"],

    "overall_model_prediction": report["overall_model_prediction"],
    "overall_prediction_probabilities": report["overall_prediction_probabilities"],
    "overall_academic_status": report["overall_academic_status"],
    "overall_recommendation": report["overall_recommendation"],

    "model_prediction": report["model_prediction"],
    "academic_status": report["academic_status"],
    "recommendation": report["recommendation"],
})

    return {
        "course_id": course.id,
        "course_title": course.title,
        "total_students": len(reports),
        "reports": reports,
    }

@app.post("/announcements")
def create_announcement(
    data: AnnouncementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")
    course = get_course_or_404(db, data.course_id)
    ensure_teacher_owns_course(current_user, course)

    ann = Announcement(
        course_id=data.course_id,
        teacher_id=current_user.id,
        title=normalize_text(data.title),
        message=normalize_text(data.message),
    )
    db.add(ann)
    db.commit()
    db.refresh(ann)

    return {
        "message": "Announcement created",
        "announcement_id": ann.id,
    }

@app.post("/announcement-comments")
def create_announcement_comment(
    data: AnnouncementCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    announcement = db.query(Announcement).filter(
        Announcement.id == data.announcement_id
    ).first()

    if not announcement:
        raise HTTPException(status_code=404, detail="Announcement not found")

    course = get_course_or_404(db, announcement.course_id)
    ensure_user_can_access_course(db, current_user, course)

    message = normalize_text(data.message)
    if not message:
        raise HTTPException(status_code=400, detail="Comment cannot be empty")

    comment = AnnouncementComment(
        announcement_id=announcement.id,
        user_id=current_user.id,
        message=message,
    )

    db.add(comment)
    db.commit()
    db.refresh(comment)

    return {
        "message": "Comment added",
        "comment_id": comment.id,
    }
    
@app.get("/announcements/{announcement_id}/comments")
def list_announcement_comments(
    announcement_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    announcement = db.query(Announcement).filter(
        Announcement.id == announcement_id
    ).first()

    if not announcement:
        raise HTTPException(status_code=404, detail="Announcement not found")

    course = get_course_or_404(db, announcement.course_id)
    ensure_user_can_access_course(db, current_user, course)

    comments = db.query(AnnouncementComment).filter(
        AnnouncementComment.announcement_id == announcement_id
    ).order_by(AnnouncementComment.created_at.asc()).all()

    user_ids = [c.user_id for c in comments]
    users = db.query(User).filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {u.id: u for u in users}

    return [
        {
            "comment_id": c.id,
            "announcement_id": c.announcement_id,
            "user_id": c.user_id,
            "user_name": user_map[c.user_id].full_name if c.user_id in user_map else None,
            "user_role": user_map[c.user_id].role if c.user_id in user_map else None,
            "message": c.message,
            "created_at": c.created_at.isoformat(),
        }
        for c in comments
    ]

@app.get("/courses/{course_id}/announcements")
def list_announcements(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_user_can_access_course(db, current_user, course)

    anns = db.query(Announcement).filter(
        Announcement.course_id == course_id
    ).order_by(Announcement.id.desc()).all()

    return [
        {
            "announcement_id": a.id,
            "course_id": a.course_id,
            "teacher_id": a.teacher_id,
            "title": a.title,
            "message": a.message,
            "created_at": a.created_at.isoformat(),
        }
        for a in anns
    ]


@app.post("/materials")
def create_material(
    data: CourseMaterialCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")
    course = get_course_or_404(db, data.course_id)
    ensure_teacher_owns_course(current_user, course)

    title = normalize_text(data.title)
    description = normalize_text(data.description)
    material_type = normalize_material_type(data.material_type)
    url = normalize_text(data.url)

    if not title:
        raise HTTPException(status_code=400, detail="Material title cannot be empty")
    if not url:
        raise HTTPException(status_code=400, detail="url cannot be empty")
    validate_url(url)

    material = CourseMaterial(
        course_id=data.course_id,
        teacher_id=current_user.id,
        title=title,
        material_type=material_type,
        url=url,
        description=description,
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    return {
        "message": "Course material created",
        "material_id": material.id,
    }


@app.get("/courses/{course_id}/materials")
def list_materials(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_user_can_access_course(db, current_user, course)

    materials = db.query(CourseMaterial).filter(
        CourseMaterial.course_id == course_id
    ).order_by(CourseMaterial.id.desc()).all()

    return [
        {
            "material_id": m.id,
            "course_id": m.course_id,
            "teacher_id": m.teacher_id,
            "title": m.title,
            "material_type": m.material_type,
            "url": m.url,
            "description": m.description,
            "created_at": m.created_at.isoformat(),
        }
        for m in materials
    ]

@app.post("/schedules")
def create_schedule(
    data: ClassScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_role(current_user, "teacher")
    course = get_course_or_404(db, data.course_id)
    ensure_teacher_owns_course(current_user, course)

    day_of_week = normalize_text(data.day_of_week)
    start_time = normalize_text(data.start_time)
    end_time = normalize_text(data.end_time)
    classroom = normalize_text(data.classroom)

    validate_day_of_week(day_of_week)
    validate_time_string(start_time, "start_time")
    validate_time_string(end_time, "end_time")

    if start_time >= end_time:
        raise HTTPException(status_code=400, detail="end_time must be later than start_time")
    if not classroom:
        raise HTTPException(status_code=400, detail="classroom cannot be empty")

    schedule = ClassSchedule(
        course_id=data.course_id,
        teacher_id=current_user.id,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        classroom=classroom,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)

    return {
        "message": "Class schedule created",
        "schedule_id": schedule.id,
    }


@app.get("/courses/{course_id}/schedules")
def list_schedules(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    ensure_user_can_access_course(db, current_user, course)

    schedules = db.query(ClassSchedule).filter(
        ClassSchedule.course_id == course_id
    ).order_by(ClassSchedule.id.asc()).all()

    return [
        {
            "schedule_id": s.id,
            "course_id": s.course_id,
            "teacher_id": s.teacher_id,
            "day_of_week": s.day_of_week,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "classroom": s.classroom,
            "created_at": s.created_at.isoformat(),
        }
        for s in schedules
    ]

@app.get("/")
def root():
    return {
        "message": "Smart Classroom Backend Running",
        "version": "3.0.1",
        "auth": "Bearer token required for protected endpoints",
    }


Base.metadata.create_all(bind=engine)