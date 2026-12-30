"""Read-only academic plan presentation helpers; legacy databases remain supported."""
from collections import defaultdict
from sqlalchemy import inspect, text
from extensions import db
from models import Department, Staff, Student, Subject, Timetable
from routes.academics import teaching_classes, _class_filter


def plan_metadata():
    inspector = inspect(db.session.connection())
    subjects, sessions = {}, {}
    if inspector.has_table('academic_plan_subject'):
        subjects = {r['subject_id']: dict(r) for r in db.session.execute(text(
            'SELECT subject_id, subject_type FROM academic_plan_subject')).mappings()}
    if inspector.has_table('academic_plan_session'):
        sessions = {r['timetable_id']: r['session_ref'] for r in db.session.execute(text(
            'SELECT timetable_id, session_ref FROM academic_plan_session')).mappings()}
    return subjects, sessions


def serialize_timetable(entries, subjects, sessions, departments, *, combine=False):
    # Only explicitly shared sessions are combined, never independent coincident slots.
    rows = []
    groups = {}
    for e in entries:
        name = e.subject.subject_name if e.subject else 'Unassigned subject'
        kind = subjects.get(e.subject_id, {}).get('subject_type')
        ref = sessions.get(e.timetable_id)
        member = dict(department_id=e.department_id,
                      department_code=departments.get(e.department_id, str(e.department_id)),
                      academic_year=e.academic_year, semester=e.semester,
                      section=e.section, subject_id=e.subject_id)
        row = dict(day_of_week=e.day_of_week, period_number=e.period_number,
                   start_time=e.start_time.strftime('%H:%M'), end_time=e.end_time.strftime('%H:%M'),
                   subject_name=name, subject_type=kind, subject_id=e.subject_id,
                   staff_name=e.staff.staff_name if e.staff else None,
                   academic_year=e.academic_year, semester=e.semester, section=e.section,
                   department_id=e.department_id, department_code=member['department_code'],
                   room_number=e.room_number, session_ref=ref, classes=[member], combined=False)
        key = (ref, e.staff_id, e.day_of_week, e.period_number, e.start_time, e.end_time,
               name, kind, e.semester)
        if combine and ref and kind == 'Theory' and key in groups:
            existing = groups[key]
            if member not in existing['classes']:
                existing['classes'].append(member)
                existing['combined'] = True
            continue
        if combine and ref and kind == 'Theory':
            groups[key] = row
        rows.append(row)
    for row in rows:
        row['classes'].sort(key=lambda m: (m['department_code'], m['academic_year'], m['section']))
    return rows


def timetable_payload(entries, *, combine=False):
    subjects, sessions = plan_metadata()
    departments = dict(db.session.query(Department.department_id, Department.department_code).all())
    return serialize_timetable(entries, subjects, sessions, departments, combine=combine)


def active_attendance_subjects(staff_id):
    if not staff_id or not db.session.get(Staff, staff_id):
        return []
    metadata, _ = plan_metadata()
    departments = dict(db.session.query(Department.department_id, Department.department_code).all())
    # Require both a real teaching allocation and students in the corresponding semester.
    candidates = Subject.query.filter_by(staff_id=staff_id).filter(
        Subject.subject_id.in_(db.session.query(Timetable.subject_id).filter_by(staff_id=staff_id).statement)
    ).order_by(Subject.subject_name, Subject.subject_id).all()
    result = []
    for subject in candidates:
        classes = teaching_classes(subject, require_schedule=True)
        if not any(Student.query.filter(_class_filter(c)).filter_by(semester=subject.semester).first()
                   for c in classes):
            continue
        result.append(dict(subject_id=subject.subject_id, subject_name=subject.subject_name,
                           subject_code=subject.subject_code, semester=subject.semester,
                           department_code=departments.get(subject.department_id),
                           subject_type=metadata.get(subject.subject_id, {}).get('subject_type')))
    return result
