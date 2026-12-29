"""Class authorization shared by academic resources and student profiles."""
from datetime import date, datetime
from pathlib import Path
import re
import uuid

from flask import Blueprint, current_app, jsonify, request, send_from_directory, session
from sqlalchemy import and_, false

from extensions import db
from models import Assignment, ClassAdvisor, Notes, Staff, Student, Subject, Timetable
from routes.accounts import STUDENT_FIELDS, account, fields

academics = Blueprint("academics", __name__, url_prefix="/api")


def _advisor_classes(staff_id):
    if not staff_id:
        return []
    return [
        row for row in ClassAdvisor.query.filter_by(staff_id=staff_id).all()
        if (row.department_id or 0) > 0 and (row.academic_year or 0) > 0
        and (row.section or "").strip() and (row.batch or "").strip()
    ]


def _class_filter(advisor):
    return and_(
        Student.department_id == advisor.department_id,
        Student.year == advisor.academic_year,
        Student.section == advisor.section,
        Student.batch == advisor.batch
    )


def teaching_classes(subject, *, require_schedule=True):
    if not subject or not subject.staff_id or not subject.department_id or not subject.semester:
        return []
    staff_id = subject.staff_id
    subject_id = subject.subject_id
    classes = _advisor_classes(staff_id)
    classes = [c for c in classes if c.department_id == subject.department_id]

    # Timetable identifies a teaching assignment but has no batch column.
    # Prefer the instructor's own batch for that class. For other classes
    # require a unique batch from the class advisor assignments.
    schedule = Timetable.query.filter_by(
        subject_id=subject_id, department_id=subject.department_id,
        semester=subject.semester
    )
    if schedule.first() is not None:
        assigned = []
        slots = schedule.filter_by(staff_id=staff_id).with_entities(
            Timetable.academic_year, Timetable.section
        ).distinct()
        for year, section in slots:
            if year <= 0 or not section.strip():
                continue
            own = [c for c in classes if c.academic_year == year and c.section == section]
            if own:
                assigned.extend(own)
                continue
            advisors = ClassAdvisor.query.filter_by(
                department_id=subject.department_id, academic_year=year, section=section
            ).all()
            if len({c.batch for c in advisors}) == 1 and (advisors[0].batch or "").strip():
                assigned.append(advisors[0])
        return assigned
    return [] if require_schedule else classes


def matches(student, advisor):
    return (student.department_id, student.year, student.section, student.batch) == (
        advisor.department_id, advisor.academic_year, advisor.section, advisor.batch)


def student_subjects(student):
    if not student or not student.batch or not student.section or not student.year or not student.semester:
        return []
    subjects = Subject.query.filter_by(department_id=student.department_id, semester=student.semester)
    return [subject.subject_id for subject in subjects
            if any(matches(student, advisor) for advisor in teaching_classes(subject))]


def visible_material(model, uid, role):
    query = model.query.join(Subject).filter(model.staff_id == Subject.staff_id)
    if role == "faculty" and uid:
        return query.filter(model.staff_id == uid)
    if role != "student" or not uid:
        return query.filter(false())
    student = db.session.get(Student, uid)
    ids = student_subjects(student)
    if not ids:
        return query.filter(false())
    query = query.filter(model.subject_id.in_(ids))
    if model is Assignment:
        query = query.filter(
            Assignment.academic_year == student.year,
            Assignment.semester == student.semester,
            Assignment.section == student.section,
            Assignment.batch == student.batch
        )
    return query


@academics.get("/student/profile")
def student_profile():
    if session.get("user_role") != "student" or not session.get("user_id"):
        return jsonify(error="Student login required."), 403
    if request.args:
        return jsonify(error="Profile selection is not permitted."), 403
    student = db.session.get(Student, session["user_id"])
    if not student:
        return jsonify(error="Student not found."), 404
    return jsonify(account(student))


@academics.get("/faculty/students/<int:student_id>")
def assigned_profile(student_id):
    uid = session.get("user_id")
    if session.get("user_role") != "faculty" or not uid:
        return jsonify(error="Faculty login required."), 403
    student = db.session.get(Student, student_id) if 0 < student_id <= 2147483647 else None
    if student and (any(matches(student, c) for c in _advisor_classes(uid)) or
                    Subject.query.filter(Subject.staff_id == uid,
                                         Subject.subject_id.in_(student_subjects(student))).first()):
        return jsonify(fields(student, STUDENT_FIELDS))
    return jsonify(error="Student not found."), 404


@academics.get("/faculty/assignment-classes/<int:subject_id>")
def assignment_classes(subject_id):
    uid = session.get("user_id")
    if session.get("user_role") != "faculty" or not uid:
        return jsonify(error="Faculty login required."), 403
    subject = Subject.query.filter_by(subject_id=subject_id, staff_id=uid).first()
    if not subject:
        return jsonify(error="Subject not assigned."), 403
    return jsonify([dict(academic_year=c.academic_year, semester=subject.semester,
                         section=c.section, batch=c.batch) for c in teaching_classes(subject)])


EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx"}


@academics.post("/faculty/assignments")
def create_assignment():
    uid = session.get("user_id")
    if session.get("user_role") != "faculty" or not uid or not db.session.get(Staff, uid):
        return jsonify(error="Faculty login required."), 403
    data = request.get_json(silent=True) if request.is_json else request.form
    required = {"subject_id", "academic_year", "semester", "section", "batch",
                "title", "description", "due_date"}
    if not data or not hasattr(data, "keys") or set(data.keys()) != required:
        return jsonify(error="Supply all assignment and class fields."), 400
    try:
        numbers = [data[key] for key in ("subject_id", "academic_year", "semester")]
        if not all(re.fullmatch(r"[1-9][0-9]{0,9}", str(n)) for n in numbers):
            raise ValueError
        subject_id, year, semester = map(int, numbers)
        if subject_id > 2147483647 or year > 4 or semester not in (year*2-1, year*2):
            raise ValueError
        title, description, section, batch = (
            data[k].strip() for k in ("title", "description", "section", "batch"))
        due = date.fromisoformat(data["due_date"])
        if due < date.today() or due.isoformat() != data["due_date"]:
            raise ValueError
        if not all((title, description, section, batch)) or not title.isprintable():
            raise ValueError
        if len(title) > 200 or len(description.encode()) > 65535 or len(section) > 10 or len(batch) > 20:
            raise ValueError
    except (AttributeError, TypeError, ValueError):
        return jsonify(error="Invalid assignment details, deadline or class."), 400

    subject = Subject.query.filter_by(subject_id=subject_id, staff_id=uid, semester=semester).first()
    if not any((c.academic_year, c.section, c.batch) == (year, section, batch)
               for c in teaching_classes(subject)):
        return jsonify(error="Subject or class not assigned."), 403

    upload = request.files.get("assignment_file")
    path = None
    if upload:
        extension = Path(upload.filename).suffix[1:].lower()
        if extension not in EXTENSIONS or not upload.stream.read(1):
            return jsonify(error="Choose a nonempty PDF, Word or PowerPoint file."), 400
        upload.stream.seek(0)
        path = Path(current_app.instance_path, "assignments", f"{uuid.uuid4().hex}.{extension}")
    item = Assignment(staff_id=uid, subject_id=subject_id, academic_year=year,
                      semester=semester, section=section, batch=batch, title=title,
                      description=description, due_date=due, created_at=datetime.now(),
                      file_url=path.name if path else None)
    try:
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            upload.save(path)
        db.session.add(item)
        db.session.flush()
        assignment_id = item.assignment_id
        db.session.commit()
    except Exception:
        db.session.rollback()
        if path:
            path.unlink(missing_ok=True)
        raise
    return jsonify(assignment_id=assignment_id, message="Assignment created."), 201


@academics.get("/notes/<int:item_id>/download", defaults={"folder": "notes"})
@academics.get("/assignments/<int:item_id>/download", defaults={"folder": "assignments"})
def download_material(item_id, folder):
    role, uid = session.get("user_role"), session.get("user_id")
    if role not in ("student", "faculty") or not uid:
        return jsonify(error="Login required."), 403
    model, key = (Notes, Notes.note_id) if folder == "notes" else (Assignment, Assignment.assignment_id)
    item = visible_material(model, uid, role).filter(key == item_id).first()
    missing = (jsonify(error="File not found."), 404)
    if not item or not item.file_url:
        return missing
    if role == "faculty":
        classes = teaching_classes(item.subject)
        if not classes:
            return missing
        if model is Assignment and not any(
            (c.academic_year, item.subject.semester, c.section, c.batch)
            == (item.academic_year, item.semester, item.section, item.batch) for c in classes
        ):
            return missing
    name = item.file_url
    if not re.fullmatch(r"[a-f0-9]{32}\.[a-z0-9]+", name) or name.split(".")[1] not in EXTENSIONS:
        return missing
    root = Path(current_app.instance_path).resolve()
    directory = root / folder
    path = directory / name
    if directory.resolve() != directory or path.resolve() != path or not path.is_file():
        return missing
    response = send_from_directory(directory, name, as_attachment=True)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
