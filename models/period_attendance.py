from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint

from extensions import db

PERIOD_STATUSES = ("Present", "Absent", "OD")
CHANGE_TYPES = ("Create", "Update")
SUBJECT_TYPES = ("Theory", "Lab")


class AttendanceSession(db.Model):
    """One concrete scheduled period occurrence for a single class cohort."""

    __tablename__ = "attendance_session"
    __table_args__ = (
        UniqueConstraint(
            "session_date",
            "timetable_id",
            "batch",
            name="uq_att_session_occurrence",
        ),
        UniqueConstraint(
            "department_id",
            "academic_year",
            "semester",
            "section",
            "batch",
            "session_date",
            "period_number",
            name="uq_att_session_class_slot",
        ),
        CheckConstraint("period_number > 0", name="ck_att_session_period_pos"),
        CheckConstraint("end_time > start_time", name="ck_att_session_time_order"),
        CheckConstraint(
            "duration_minutes > 0 AND duration_minutes <= 360",
            name="ck_att_session_duration_range",
        ),
        CheckConstraint(
            "academic_year BETWEEN 1 AND 4",
            name="ck_att_session_year_range",
        ),
        CheckConstraint(
            "semester IN (academic_year * 2 - 1, academic_year * 2)",
            name="ck_att_session_sem_matches_year",
        ),
        Index(
            "ix_att_session_class_date",
            "department_id",
            "academic_year",
            "semester",
            "section",
            "batch",
            "session_date",
        ),
        Index("ix_att_session_subject_date", "subject_id", "session_date"),
        Index("ix_att_session_staff_date", "staff_id", "session_date"),
        Index("ix_att_session_ref_date", "session_ref", "session_date"),
        Index("ix_att_session_group_date", "group_ref", "session_date"),
        Index("ix_att_session_save_batch", "save_batch_id"),
    )

    session_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    session_date = db.Column(db.Date, nullable=False)
    timetable_id = db.Column(
        db.Integer,
        db.ForeignKey("timetable.timetable_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # Class-specific identity snapshots (5-tuple: dept, year, semester, section, batch)
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("department.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    academic_year = db.Column(db.Integer, nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    section = db.Column(db.String(10), nullable=False)
    batch = db.Column(db.String(20), nullable=False)

    # Subject, instructor and scheduled period snapshots (immutable historical values)
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subject.subject_id", ondelete="RESTRICT"),
        nullable=False,
    )
    staff_id = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="RESTRICT"),
        nullable=False,
    )
    period_number = db.Column(db.SmallInteger, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    duration_minutes = db.Column(db.SmallInteger, nullable=False)
    subject_type = db.Column(
        db.Enum(*SUBJECT_TYPES, name="attendance_session_subject_type"),
        nullable=True,
    )
    group_ref = db.Column(db.String(20), nullable=True)
    session_ref = db.Column(db.String(20), nullable=True)
    room_number = db.Column(db.String(30), nullable=True)
    is_combined = db.Column(db.Boolean, nullable=False, default=False)
    save_batch_id = db.Column(db.String(36), nullable=True)

    created_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False)

    subject = db.relationship("Subject")
    department = db.relationship("Department")
    instructor = db.relationship("Staff", foreign_keys=[staff_id])
    creator = db.relationship("Staff", foreign_keys=[created_by])
    timetable = db.relationship("Timetable")
    records = db.relationship(
        "PeriodAttendance",
        back_populates="session",
        cascade="save-update, merge",
    )


class PeriodAttendance(db.Model):
    """Per-student attendance status within one attendance_session."""

    __tablename__ = "period_attendance"
    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "student_id",
            name="uq_period_att_session_student",
        ),
        UniqueConstraint(
            "period_attendance_id",
            "session_id",
            name="uq_period_att_id_session",
        ),
        CheckConstraint("row_version >= 1", name="ck_period_att_row_version_pos"),
        Index("ix_period_att_student_session", "student_id", "session_id"),
        Index("ix_period_att_session_status", "session_id", "status"),
    )

    period_attendance_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    session_id = db.Column(
        db.Integer,
        db.ForeignKey("attendance_session.session_id", ondelete="RESTRICT"),
        nullable=False,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("student.student_id", ondelete="RESTRICT"),
        nullable=False,
    )
    status = db.Column(
        db.Enum(*PERIOD_STATUSES, name="period_attendance_status"),
        nullable=False,
    )
    row_version = db.Column(db.Integer, nullable=False, default=1)
    marked_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    marked_at = db.Column(db.DateTime, nullable=False)
    updated_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_at = db.Column(db.DateTime, nullable=True)

    session = db.relationship("AttendanceSession", back_populates="records")
    student = db.relationship("Student")
    marker = db.relationship("Staff", foreign_keys=[marked_by])
    updater = db.relationship("Staff", foreign_keys=[updated_by])


class PeriodAttendanceChange(db.Model):
    """Immutable append-only audit log for initial creates and corrections."""

    __tablename__ = "period_attendance_change"
    __table_args__ = (
        ForeignKeyConstraint(
            ["period_attendance_id", "session_id"],
            ["period_attendance.period_attendance_id", "period_attendance.session_id"],
            name="fk_pac_record_session",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(change_type = 'Create' AND previous_status IS NULL) OR "
            "(change_type = 'Update' AND previous_status IS NOT NULL)",
            name="ck_pac_change_type_prev",
        ),
        Index("ix_pac_record_seq", "period_attendance_id", "change_id"),
        Index("ix_pac_session_time", "session_id", "changed_at"),
        Index("ix_pac_save_batch", "save_batch_id"),
    )

    change_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    period_attendance_id = db.Column(db.Integer, nullable=False)
    session_id = db.Column(
        db.Integer,
        db.ForeignKey("attendance_session.session_id", ondelete="RESTRICT"),
        nullable=False,
    )
    change_type = db.Column(
        db.Enum(*CHANGE_TYPES, name="period_attendance_change_type"),
        nullable=False,
    )
    previous_status = db.Column(
        db.Enum(*PERIOD_STATUSES, name="period_attendance_prev_status"),
        nullable=True,
    )
    new_status = db.Column(
        db.Enum(*PERIOD_STATUSES, name="period_attendance_new_status"),
        nullable=False,
    )
    reason = db.Column(db.String(255), nullable=True)
    save_batch_id = db.Column(db.String(36), nullable=True)
    changed_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    changed_at = db.Column(db.DateTime, nullable=False)

    changer = db.relationship("Staff", foreign_keys=[changed_by])
