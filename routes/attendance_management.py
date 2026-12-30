"""Class-scoped attendance sheets, corrections and XLSX export."""
from datetime import date, datetime, timezone
from io import BytesIO

from flask import Blueprint, current_app, jsonify, request, send_file, session
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from extensions import db
from models import Attendance, Staff, Student, Subject
from routes.academics import _advisor_classes, _class_filter, teaching_classes

attendance_management = Blueprint('attendance_management', __name__,
                                  url_prefix='/api/faculty/attendance/manage')
STATUSES = ('Present', 'Absent', 'Leave', 'OD')


class AttendanceChange(db.Model):
    __tablename__ = 'attendance_change'
    change_id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(db.Integer, db.ForeignKey('attendance.attendance_id', ondelete='CASCADE'), nullable=False, index=True)
    previous_status = db.Column(db.Enum(*STATUSES))
    new_status = db.Column(db.Enum(*STATUSES), nullable=False)
    changed_by = db.Column(db.Integer, db.ForeignKey('staff.staff_id', ondelete='SET NULL'), index=True)
    changed_at = db.Column(db.DateTime, nullable=False)


class RequestError(Exception):
    def __init__(self, message, code=400):
        self.message, self.code = message, code


@attendance_management.errorhandler(RequestError)
def request_error(error):
    db.session.rollback()
    return jsonify(error=error.message), error.code


@attendance_management.before_request
def faculty_only():
    uid = session.get('user_id')
    if session.get('user_role') != 'faculty' or not uid or not db.session.get(Staff, uid):
        return jsonify(error='Faculty login required.'), 403


@attendance_management.after_request
def prevent_cached_sheets(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


def positive_int(value, field):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 10:
        value = int(value)
    if type(value) is not int or not 0 < value <= 2147483647:
        raise RequestError(f'Invalid {field}.')
    return value


def class_key(row):
    return (row.department_id, row.academic_year, row.section, row.batch)


def authorized_classes(data):
    uid = session['user_id']
    subject_id = data.get('subject_id')
    subject = None
    if subject_id is not None:
        subject_id = positive_int(subject_id, 'subject ID')
        subject = Subject.query.filter_by(subject_id=subject_id, staff_id=uid).first()
        if not subject:
            raise RequestError('Subject not assigned to you.', 403)
        classes = teaching_classes(subject, require_schedule=False)
    else:
        classes = _advisor_classes(uid)
    return subject, {class_key(c): c for c in classes}


@attendance_management.get('/classes')
def classes():
    subject, allowed = authorized_classes(request.args)
    return jsonify([dict(department_id=d, academic_year=y, section=s, batch=b)
                    for d, y, s, b in sorted(allowed)])


def scope(data):
    subject, allowed = authorized_classes(data)
    department = positive_int(data.get('department_id'), 'department ID')
    year = positive_int(data.get('academic_year'), 'academic year')
    section, batch = data.get('section'), data.get('batch')
    if not isinstance(section, str) or not section or len(section) > 10 or not isinstance(batch, str) or not batch or len(batch) > 20:
        raise RequestError('Select a valid class and batch.')
    key = (department, year, section, batch)
    if key not in allowed:
        raise RequestError('Class is not assigned to you.', 403)
    raw_date = data.get('attendance_date')
    try:
        day = date.fromisoformat(raw_date)
        if day.isoformat() != raw_date:
            raise ValueError
    except (TypeError, ValueError):
        raise RequestError('Select a valid attendance date.')
    roster = Student.query.filter(_class_filter(allowed[key]))
    if subject is not None:
        roster = roster.filter_by(semester=subject.semester)
    return subject, day, key, roster


def read_sheet(roster, subject, day, lock=False):
    # Serialize all attendance writers on the student rows, as the legacy API does.
    query = roster.order_by(Student.student_id)
    students = (query.with_for_update() if lock else query).all()
    if not students:
        raise RequestError('No students in this class.', 404)
    ids = [s.student_id for s in students]
    subject_id = subject.subject_id if subject is not None else None
    query = Attendance.query.filter(Attendance.student_id.in_(ids),
                                    Attendance.attendance_date == day,
                                    Attendance.subject_id == subject_id).order_by(Attendance.attendance_id)
    entries = (query.with_for_update() if lock else query).all()
    saved = {}
    for a in entries:
        if a.student_id in saved:
            raise RequestError('Duplicate existing attendance records. Ask an administrator to review them.', 409)
        saved[a.student_id] = a
    history = []
    if entries:
        query = AttendanceChange.query.filter(AttendanceChange.attendance_id.in_([a.attendance_id for a in entries])).order_by(AttendanceChange.change_id)
        history = (query.with_for_update() if lock else query).all()
    latest = {h.attendance_id: h.change_id for h in history}
    def version(a):
        return f'{a.attendance_id}:{a.status}:{a.marked_by}:{latest.get(a.attendance_id, 0)}' if a else None
    students.sort(key=lambda s: (s.register_no or '', s.student_id))
    rows = [dict(student_id=s.student_id, register_no=s.register_no,
                 student_name=f'{s.first_name} {s.last_name or ""}'.strip(),
                 status=saved[s.student_id].status if s.student_id in saved else None,
                 version=version(saved.get(s.student_id))) for s in students]
    state = ('Pending' if not saved else 'Partially uploaded' if len(saved) < len(students)
             else 'Updated' if history else 'Uploaded')
    return students, saved, history, rows, state


@attendance_management.get('/sheet')
def sheet():
    subject, day, key, roster = scope(request.args)
    _, _, history, rows, state = read_sheet(roster, subject, day)
    return jsonify(rows=rows, status=state, saved_count=sum(row['version'] is not None for row in rows),
                   total=len(rows), correction_count=len(history))


@attendance_management.route('/sheet', methods=['POST', 'PATCH'])
def save_sheet():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise RequestError('JSON object required.')
    subject, day, key, roster = scope(data)
    students, saved, _, current, _ = read_sheet(roster, subject, day, lock=True)
    updating = request.method == 'PATCH'
    if bool(saved) != updating:
        raise RequestError('Attendance state changed. Reload the sheet before saving.', 409)
    records = data.get('records')
    if not isinstance(records, list) or len(records) != len(students):
        raise RequestError('Provide attendance for every student in the selected class.')
    expected = {r['student_id']: r['version'] for r in current}
    seen = set()
    for record in records:
        if not isinstance(record, dict):
            raise RequestError('Invalid attendance row.')
        sid, status = record.get('student_id'), record.get('status')
        if type(sid) is not int or sid in seen or status not in STATUSES:
            raise RequestError('Invalid or duplicate student ID or attendance status.')
        if sid not in expected:
            raise RequestError('Student is outside the selected class.', 403)
        if 'version' not in record or record['version'] != expected[sid]:
            raise RequestError('Attendance changed since you loaded it. Reload and try again.', 409)
        seen.add(sid)
    uid = session['user_id']
    changed = 0
    try:
        for record in records:
            sid, status = record['student_id'], record['status']
            entry = saved.get(sid)
            previous = entry.status if entry else None
            if entry is not None and previous == status:
                continue
            if entry is None:
                entry = Attendance(student_id=sid, subject_id=subject.subject_id if subject else None,
                                   attendance_date=day, status=status, marked_by=uid)
                db.session.add(entry)
                db.session.flush()
            else:
                entry.status = status
                entry.marked_by = uid
            if updating:
                db.session.add(AttendanceChange(attendance_id=entry.attendance_id,
                    previous_status=previous, new_status=status, changed_by=uid,
                    changed_at=datetime.now(timezone.utc).replace(tzinfo=None)))
            changed += 1
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Attendance sheet save failed')
        return jsonify(error='Attendance was not saved. Reload the sheet and try again.'), 500
    message = ('Attendance uploaded successfully!' if not updating else
               'Attendance updated successfully!' if changed else 'No attendance changes to save.')
    return jsonify(message=message, changed_count=changed), 200 if updating else 201


def write_row(ws, values):
    ws.append(values)
    # Keep names, register numbers and other strings as literal Excel text.
    for cell in ws[ws.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = 's'


def style_sheet(ws, header, widths):
    for cell in ws[header]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='23415E')
    for letter, width in widths.items():
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = f'A{header + 1}'
    ws.auto_filter.ref = f'A{header}:{ws.cell(ws.max_row, sum(cell.value is not None for cell in ws[header])).coordinate}'


@attendance_management.get('/export')
def export_sheet():
    subject, day, key, roster = scope(request.args)
    students, saved, history, rows, state = read_sheet(roster, subject, day)
    wb = Workbook()
    ws = wb.active
    ws.title = 'Attendance'
    write_row(ws, ['EduSphere attendance', state])
    write_row(ws, ['Date', day.isoformat(), 'Department ID', key[0]])
    write_row(ws, ['Year', key[1], 'Section', key[2], 'Batch', key[3]])
    write_row(ws, ['Subject', subject.subject_name if subject else 'Overall class attendance'])
    write_row(ws, ['Register number', 'Student name', 'Attendance status'])
    for row in rows:
        write_row(ws, [row['register_no'], row['student_name'], row['status'] or 'Not uploaded'])
    style_sheet(ws, 5, {'A': 27, 'B': 35, 'C': 23, 'D': 19, 'E': 14, 'F': 18})
    changes = wb.create_sheet('Correction history')
    write_row(changes, ['Register number', 'Previous status', 'New status', 'Staff ID', 'Changed at (UTC)'])
    register = {a.attendance_id: s.register_no for s in students if (a := saved.get(s.student_id)) is not None}
    for h in history:
        write_row(changes, [register.get(h.attendance_id, ''), h.previous_status or 'Not uploaded',
                           h.new_status, h.changed_by, h.changed_at.isoformat(sep=' ')])
    style_sheet(changes, 1, {'A': 27, 'B': 23, 'C': 20, 'D': 15, 'E': 29})
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    name = f'attendance-D{key[0]}-Y{key[1]}-{day.isoformat()}.xlsx'
    response = send_file(buffer, as_attachment=True, download_name=name,
                         mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response.headers['Cache-Control'] = 'no-store'
    return response
