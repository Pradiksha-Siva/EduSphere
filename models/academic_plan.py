from extensions import db


class AcademicPlanSubject(db.Model):
    __tablename__ = "academic_plan_subject"

    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subject.subject_id", ondelete="CASCADE"),
        primary_key=True,
    )

    proposal_ref = db.Column(
        db.String(20),
        unique=True,
        nullable=False,
    )

    subject_type = db.Column(
        db.Enum("Theory", "Lab", name="academic_plan_subject_type"),
        nullable=False,
    )

    teaching_unit = db.Column(
        db.String(20),
        nullable=False,
    )

    subject = db.relationship("Subject")


class AcademicPlanSession(db.Model):
    __tablename__ = "academic_plan_session"

    timetable_id = db.Column(
        db.Integer,
        db.ForeignKey("timetable.timetable_id", ondelete="CASCADE"),
        primary_key=True,
    )

    group_ref = db.Column(
        db.String(20),
        nullable=False,
    )

    session_ref = db.Column(
        db.String(20),
        nullable=False,
        index=True,
    )

    timetable = db.relationship("Timetable")
