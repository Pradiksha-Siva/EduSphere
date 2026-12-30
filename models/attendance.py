from extensions import db


class Attendance(db.Model):
    __tablename__ = "attendance"

    attendance_id = db.Column(
        db.Integer,
        primary_key=True
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("student.student_id")
    )

    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subject.subject_id")
    )

    @property
    def is_overall(self):
        return self.subject_id is None

    attendance_date = db.Column(
        db.Date
    )

    status = db.Column(
        db.Enum("Present", "Absent", "Leave", "OD")
    )

    marked_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id")
    )

    student = db.relationship(
        "Student",
        back_populates="attendance_records"
    )

    subject = db.relationship(
        "Subject",
        back_populates="attendance_records"
    )

    staff = db.relationship(
        "Staff",
        back_populates="attendance_records"
    )


class AttendanceChange(db.Model):
    __tablename__ = "attendance_change"

    change_id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(
        db.Integer,
        db.ForeignKey("attendance.attendance_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status = db.Column(db.Enum("Present", "Absent", "Leave", "OD"))
    new_status = db.Column(db.Enum("Present", "Absent", "Leave", "OD"), nullable=False)
    changed_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="SET NULL"),
        index=True,
    )
    changed_at = db.Column(db.DateTime, nullable=False)