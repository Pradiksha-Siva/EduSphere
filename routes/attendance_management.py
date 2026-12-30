"""Class-scoped attendance sheets, corrections and XLSX export."""
from datetime import date, datetime, timezone
from io import BytesIO

from flask import Blueprint, current_app, jsonify, request, send_file, session
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from extensions import db
from models import Attendance, AttendanceChange, Staff, Student, Subject
from routes.academics import _advisor_classes, _class_filter, teaching_classes

attendance_management = Blueprint('attendance_management', __name__,
                                  url_prefix='/api/faculty/attendance/manage')
STORED_STATUSES = ('Present', 'Absent', 'Leave', 'OD')
STATUSES = ('Present', 'Absent', 'OD')


def attendance_status(value):
    """Legacy Leave is an absence in attendance views, not a new marking option."""
    return 'Absent' if value == 'Leave' else value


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
                 status=attendance_status(saved[s.student_id].status) if s.student_id in saved else None,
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
    if data.get("subject_id") is not None and current_app.config.get("PERIOD_ATTENDANCE_ENABLED"):
        raise RequestError("Daily subject attendance is read-only. Use scheduled period attendance.", 409)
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
            if entry is not None and attendance_status(previous) == status:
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


def build_sheet_workbook(data):
    subject, day, key, roster = scope(data)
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
    style_sheet(ws, 5, {'A': 29, 'B': 40, 'C': 24, 'D': 19, 'E': 18, 'F': 20})
    from openpyxl.styles import Alignment, Border, Side
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = '185C37'
    ws.row_dimensions[1].height = 28
    for cell in ws[1]:
        cell.fill = PatternFill('solid', fgColor='173B55')
        cell.font = Font(bold=True, color='FFFFFF', size=13)
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    for i in (2, 3, 4):
        ws.row_dimensions[i].height = 24
        for cell in ws[i]:
            cell.fill = PatternFill('solid', fgColor='EFF4F8')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
    ws.row_dimensions[4].height = 33
    ws.row_dimensions[5].height = 30
    for cell in ws[5][:3]:
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    for i in range(6, ws.max_row + 1):
        ws.row_dimensions[i].height = 24
        for cell in ws[i][:3]:
            cell.fill = PatternFill('solid', fgColor='F2F6F8' if i % 2 else 'FFFFFF')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
            cell.border = Border(bottom=Side(style='thin', color='DCE5EB'))
        cell = ws.cell(i, 3)
        colors = {'Present': ('E0F2E5', '17613A'), 'Absent': ('FCE5E5', 'A22626'),
                  'OD': ('E1EEFC', '1D4C87'), 'Not uploaded': ('F4F7FA', '43576A')}
        if cell.value in colors:
            fill, ink = colors[cell.value]
            cell.fill = PatternFill('solid', fgColor=fill)
            cell.font = Font(bold=True, color=ink)
        cell.alignment = Alignment(horizontal='center', vertical='center')
    changes = wb.create_sheet('Correction history')
    write_row(changes, ['Register number', 'Previous status', 'New status', 'Staff ID', 'Changed at (UTC)'])
    register = {a.attendance_id: s.register_no for s in students if (a := saved.get(s.student_id)) is not None}
    for h in history:
        write_row(changes, [register.get(h.attendance_id, ''), h.previous_status or 'Not uploaded',
                           h.new_status, h.changed_by, h.changed_at.isoformat(sep=' ')])
    style_sheet(changes, 1, {'A': 27, 'B': 23, 'C': 20, 'D': 15, 'E': 29})
    name = f'attendance-D{key[0]}-Y{key[1]}-{day.isoformat()}.xlsx'
    return wb, name


@attendance_management.get('/export')
def export_sheet():
    wb, name = build_sheet_workbook(request.args)
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    response = send_file(buffer, as_attachment=True, download_name=name,
                         mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response.headers['Cache-Control'] = 'no-store'
    return response

def history_report(data):
    """Current authorized roster only; no unrecorded date is counted as absence."""
    from datetime import timedelta

    def parse_day(field):
        raw = data.get(field)
        try:
            day = date.fromisoformat(raw)
            if day.isoformat() != raw:
                raise ValueError
            return day
        except (TypeError, ValueError):
            raise RequestError(f'Select a valid {field.replace("_", " ")}.')

    ranged = 'start_date' in data or 'end_date' in data
    start, end = (parse_day('start_date'), parse_day('end_date')) if ranged else (None, None)
    if ranged and (end < start or (end - start).days >= 93):
        raise RequestError('Select a date range of 1 to 93 days.')
    subject, _, key, roster = scope({**data, 'attendance_date': (start or date.today()).isoformat()})
    students = roster.order_by(Student.register_no, Student.student_id).all()
    if not students:
        raise RequestError('No students in this class.', 404)
    search = data.get('search', '').strip()
    if len(search) > 100:
        raise RequestError('Student search must be at most 100 characters.')
    if search:
        term = search.casefold()
        students = [s for s in students if term in (s.register_no or '').casefold()
                    or term in f'{s.first_name} {s.last_name or ""}'.casefold()]
    by_id = {s.student_id: s for s in students}
    query = Attendance.query.filter(Attendance.student_id.in_(by_id),
                  Attendance.subject_id == (subject.subject_id if subject else None),
                  Attendance.attendance_date.isnot(None))
    if ranged:
        query = query.filter(Attendance.attendance_date >= start, Attendance.attendance_date <= end)
    entries = query.order_by(Attendance.attendance_date, Attendance.student_id).all() if by_id else []
    def empty_day(day):
        return dict(date=day, total=len(students), recorded=0, present=0, absent=0, od=0, unknown=0)
    daily = {}
    if ranged:
        for offset in range((end - start).days + 1):
            day = (start + timedelta(days=offset)).isoformat()
            daily[day] = empty_day(day)
    records, seen = [], set()
    for entry in entries:
        day = entry.attendance_date.isoformat()
        pair = (day, entry.student_id)
        if pair in seen:
            raise RequestError('Duplicate existing attendance records. Ask an administrator to review them.', 409)
        seen.add(pair)
        student = by_id[entry.student_id]
        counts = daily.setdefault(day, empty_day(day))
        counts['recorded'] += 1
        status = attendance_status(entry.status)
        if status not in STATUSES:
            status = 'Unknown'
        counts[status.lower()] += 1
        records.append(dict(date=day, student_id=student.student_id,
                            register_no=student.register_no,
                            student_name=f'{student.first_name} {student.last_name or ""}'.strip(),
                            status=status))
    for counts in daily.values():
        counts['unrecorded'] = counts['total'] - counts['recorded']
        counts['status'] = ('No records' if not counts['recorded'] else
                            'Partial' if counts['unrecorded'] else 'Recorded')
    report = dict(start_date=start.isoformat() if ranged else min(daily, default=None),
                  end_date=end.isoformat() if ranged else max(daily, default=None),
                  student_count=len(students), search=search, days=list(daily.values()), records=records,
                  students=[dict(student_id=s.student_id, register_no=s.register_no,
                                 student_name=f'{s.first_name} {s.last_name or ""}'.strip()) for s in students],
                  subject=subject.subject_name if subject else 'Overall class attendance',
                  note='Current assigned roster only. No records does not mean absent or a scheduled class.')
    return report, key


@attendance_management.get('/history')
def history():
    report, _ = history_report(request.args)
    return jsonify(report)


def _build_history_snapshot(data):
    """Polished monthly attendance reports; shared by Google Sheets and XLSX."""
    from collections import defaultdict, Counter
    from openpyxl.utils import get_column_letter
    from openpyxl.styles import Alignment, Border, Side

    from calendar import monthrange

    # Calendar selection is a separate view, never the cumulative denominator.
    ranged = 'start_date' in data or 'end_date' in data
    selected = history_report(data)[0] if ranged else None  # validate exact range and authorization
    full_scope = {k: data[k] for k in ('department_id', 'academic_year', 'section', 'batch', 'subject_id', 'search') if k in data}
    report, key = history_report(full_scope)
    through = date.today().isoformat()
    records = [r for r in report['records'] if r['date'] <= through]
    students = report['students']
    months = defaultdict(list)
    for row in records:
        months[row['date'][:7]].append(row)
    month_names = ('January', 'February', 'March', 'April', 'May', 'June',
                   'July', 'August', 'September', 'October', 'November', 'December')
    headers = ['Register number', 'Student name', 'Total recorded', 'Present', 'Absent', 'OD', 'Attendance (%)']
    widths = dict(A=23, B=35, C=20, D=16, E=16, F=16, G=21)
    palette = {'Present': ('E0F2E5', '17613A'), 'Absent': ('FCE5E5', 'A22626'),
               'OD': ('E1EEFC', '1D4C87'), 'Unknown': ('FFF1D0', '875B00')}
    navy, green = '173B55', '17613A'
    thin = Side(style='thin', color='DCE5EB')

    def totals(rows):
        counts = Counter(r['status'] for r in rows)
        total = len(rows)
        # Preserve the existing denominator even if historical data has an invalid status.
        return [total, counts['Present'], counts['Absent'], counts['OD'],
                round(100 * counts['Present'] / total, 2) if total else None]

    def make_tab(ws, title, rows, daily=False, cutoff=None, period=None):
        ws.title = title
        dates = sorted({r['date'] for r in rows})
        by_student = defaultdict(list)
        by_day = {}
        for row in rows:
            by_student[row['student_id']].append(row)
            by_day[(row['student_id'], row['date'])] = row['status']
        invalid = sum(r['status'] not in ('Present', 'Absent', 'OD') for r in rows)
        note = ('Warning: %d invalid record(s) included in Total recorded. Ask admin to review.' % invalid
                if invalid else 'Current roster only. Blank = not recorded. OD counted separately.')
        # No merges cross the frozen B/C boundary (Google Sheets compatible).
        write_row(ws, ['EduSphere | ' + title, None, report['subject'] + (f' | {period}' if period else '')])
        write_row(ws, ['Department ID', key[0], 'Year', key[1], 'Section', key[2]])
        write_row(ws, ['Batch', key[3], 'First record', dates[0] if dates else 'No records',
                       'Last record', dates[-1] if dates else 'No records'])
        write_row(ws, ['Report through', cutoff or through, 'Student filter', report['search'] or 'All students'])
        write_row(ws, [note, None, 'Attendance (%) = Present / Total recorded × 100.'])
        write_row(ws, ['Class totals', len(students), *totals(rows)])
        write_row(ws, headers + (dates if daily else []))
        for student in students:
            sid = student['student_id']
            write_row(ws, [student['register_no'], student['student_name'], *totals(by_student[sid])]
                      + ([by_day.get((sid, day)) for day in dates] if daily else []))
        all_widths = dict(widths)
        if daily:
            all_widths.update({get_column_letter(i): 15 for i in range(8, 8 + len(dates))})
        style_sheet(ws, 7, all_widths)
        ws.freeze_panes = 'C8'
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = '185C37' if not daily else '487C9B'
        for region in ('A1:B1', 'C1:G1', 'D4:G4', 'A5:B5', 'C5:G5'):
            ws.merge_cells(region)
        for row_number, height in ((1, 36), (2, 23), (3, 23), (4, 23), (5, 42), (6, 26), (7, 33)):
            ws.row_dimensions[row_number].height = height
        for cell in ws[1]:
            cell.fill = PatternFill('solid', fgColor=navy)
            cell.font = Font(name='Calibri', size=13, bold=True, color='FFFFFF')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        for row_number in (2, 3, 4):
            for cell in ws[row_number][:7]:
                cell.fill = PatternFill('solid', fgColor='EFF4F8')
                cell.font = Font(name='Calibri', size=11, color=navy, bold=cell.column in (1, 3, 5))
                cell.alignment = Alignment(vertical='center', wrap_text=True, horizontal='left')
        for coord in ('A5', 'C5'):
            cell = ws[coord]
            cell.font = Font(name='Calibri', size=10, italic=True, color='875B00' if invalid and coord=='A5' else '43576A')
            cell.fill = PatternFill('solid', fgColor='FFF1D0' if invalid and coord=='A5' else 'F4F7FA')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        for cell in ws[6][:7]:
            cell.font = Font(name='Calibri', bold=True, color=green)
            cell.fill = PatternFill('solid', fgColor='E0F2E5')
            cell.alignment = Alignment(vertical='center', horizontal='left' if cell.column == 1 else 'center')
        for cell in ws[7]:
            cell.font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor=navy)
            cell.alignment = Alignment(vertical='center', horizontal='left' if cell.column <= 2 else 'center', wrap_text=True)
        ws['G6'].number_format = '0.00"%"'
        for index in range(8, ws.max_row + 1):
            ws.row_dimensions[index].height = 24
            for cell in ws[index]:
                col = cell.column
                cell.font = Font(name='Calibri', size=11, color='203749')
                cell.fill = PatternFill('solid', fgColor='F2F6F8' if index % 2 else 'FFFFFF')
                cell.alignment = Alignment(vertical='center', horizontal='left' if col <= 2 else 'center', wrap_text=col <= 2)
                cell.border = Border(bottom=thin)
                status = ({4:'Present', 5:'Absent', 6:'OD'}.get(col) if col <= 7 and isinstance(cell.value, int) and cell.value > 0
                          else cell.value if col >= 8 else None)
                if status in palette:
                    fill, ink = palette[status]
                    cell.fill = PatternFill('solid', fgColor=fill)
                    cell.font = Font(name='Calibri', size=11, bold=True, color=ink)
            ws.cell(index, 7).number_format = '0.00"%"'
        # Preserve invalid status details in the monthly grid and warning, not a permanent column.
        # The exported workbook remains a snapshot rather than a database editor.

    wb = Workbook()
    make_tab(wb.active, 'Overall Attendance', records)
    for month, rows in sorted(months.items()):
        year, number = map(int, month.split('-'))
        month_end = date(year, number, monthrange(year, number)[1]).isoformat()
        make_tab(wb.create_sheet(), f'{month_names[number - 1]} {year}', rows,
                 daily=True, cutoff=min(through, month_end))
    if selected is not None:
        start, end = selected['start_date'], selected['end_date']
        selected_rows = [r for r in records if start <= r['date'] <= end]
        make_tab(wb.create_sheet(), 'Selected Period', selected_rows, daily=True,
                 cutoff=min(through, end), period=f'{start} to {end}')
    suffix = f'{min((r["date"] for r in records), default=through)}-{through}'
    return wb, f'attendance-history-D{key[0]}-Y{key[1]}-{suffix}.xlsx'

def _build_editable_register(data, *, editable=True):
    """Professional attendance register; only monthly daily cells are edit inputs."""
    from openpyxl.styles import Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.workbook.properties import CalcProperties
    from models import Department

    wb, filename = _build_history_snapshot(data)
    wb.calculation = CalcProperties(calcMode='auto', fullCalcOnLoad=True, forceFullCalc=True)
    monthly = [ws for ws in wb.worksheets if ws.title not in ('Overall Attendance', 'Selected Period')]
    date_sources = {ws.cell(7, col).value: (ws.title, get_column_letter(col), ws.max_row)
                    for ws in monthly for col in range(8, ws.max_column + 1)}
    palette = {'Present': ('E0F2E5', '17613A'), 'Absent': ('FCE5E5', 'A22626'),
               'OD': ('E1EEFC', '1D4C87'), 'Unknown': ('FFF1D0', '875B00')}
    dept_id = wb.active['B2'].value
    department = db.session.get(Department, dept_id)
    department_name = department.department_name if department else f'Department {dept_id}'
    navy = '203C52'
    for ws in wb.worksheets:
        is_month = ws in monthly
        is_period = ws.title == 'Selected Period'
        daily = is_month or is_period
        last_row, last_col = ws.max_row, ws.max_column
        original_note = ws['A5'].value or ''
        subject = ws['C1'].value or 'Overall class attendance'
        year, section, batch = ws['D2'].value, ws['F2'].value, ws['B3'].value
        first, through, student_filter = ws['D3'].value, ws['B4'].value, ws['D4'].value
        ws['A1'] = 'EduSphere | Attendance Register'
        ws['C1'] = ws.title
        ws['A2'], ws['B2'], ws['C2'], ws['D2'], ws['E2'], ws['F2'] = ('Department', department_name, 'Year', year, 'Section', section)
        ws['A3'], ws['B3'], ws['C3'], ws['D3'], ws['E3'], ws['F3'] = ('Batch', batch, 'First record', first, 'Report through', through)
        ws['A4'], ws['B4'], ws['C4'], ws['D4'] = ('Student scope', student_filter, 'Attendance type', subject)
        ws['A5'] = ('At export: ' + original_note) if 'invalid record' in original_note else ('Edit daily statuses in monthly tabs. Blank = not recorded.' if editable else 'Read-only attendance snapshot.')
        ws['C5'] = ('Present ÷ Recorded × 100 • OD counted separately. Report edits do not sync to EduSphere.' if editable else 'Present ÷ Recorded × 100 • OD counted separately. Blank = not recorded.')
        # Reassert text types: database values must not become executable formulas.
        for coord in ('A1','C1','A2','B2','C2','E2','F2','A3','B3','C3','D3','E3','F3','A4','B4','C4','D4','A5','C5'):
            if isinstance(ws[coord].value, str):
                ws[coord].data_type = 's'
        ws['A6'] = f'Class total  |  {last_row - 7} students'
        ws['B6'] = None
        ws.merge_cells('A6:B6')
        ws['C7'] = 'Recorded'
        ws['G7'] = 'Attendance (%)'
        for col, width in {'A':23,'B':38,'C':16,'D':15,'E':16,'F':17,'G':19}.items():
            ws.column_dimensions[col].width = width
        for col in range(8, last_col + 1):
            ws.column_dimensions[get_column_letter(col)].width = 14
        ws.row_dimensions[1].height = 32
        ws.row_dimensions[2].height = 32
        ws.row_dimensions[3].height = 28
        ws.row_dimensions[4].height = 30
        ws.row_dimensions[5].height = 34
        ws.row_dimensions[6].height = 28
        ws.row_dimensions[7].height = 30
        ws['A1'].font = Font(name='Calibri', size=16, bold=True, color='FFFFFF')
        ws['C1'].font = Font(name='Calibri', size=16, bold=True, color='FFFFFF')
        for cell in ws[7]:
            cell.fill = PatternFill('solid', fgColor=navy)
        ws['A5'].alignment = Alignment(vertical='center', wrap_text=True)
        ws['C5'].alignment = Alignment(vertical='center', wrap_text=True)
        ws['A6'].alignment = Alignment(vertical='center', horizontal='left')
        ws.print_title_rows = '1:7'
        ws.print_options.horizontalCentered = True
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_area = f'A1:{get_column_letter(last_col)}{last_row}'
        if not editable:
            continue
        for r in range(8, last_row + 1):
            if daily and last_col >= 8:
                if is_period:
                    for col in range(8, last_col + 1):
                        title, letter, source_end = date_sources[ws.cell(7, col).value]
                        keys = f"'{title}'!$A$8:$A${source_end}"
                        values = f"'{title}'!${letter}$8:${letter}${source_end}"
                        ref = f'INDEX({values},MATCH($A{r},{keys},0))'
                        ws.cell(r, col, f'=IFERROR(IF(COUNTIFS({keys},$A{r},{values},"<>")=0,"",{ref}),"")')
                span = f'H{r}:{get_column_letter(last_col)}{r}'
                ws.cell(r, 3, f'=SUMPRODUCT(--({span}<>""))')
                for col, status in ((4,'Present'), (5,'Absent'), (6,'OD')):
                    ws.cell(r, col, f'=COUNTIF({span},"{status}")')
            elif not daily and monthly:
                for col in range(3, 7):
                    letter = get_column_letter(col)
                    refs = ','.join(f"SUMIF('{tab.title}'!$A$8:$A${tab.max_row},$A{r},'{tab.title}'!${letter}$8:${letter}${tab.max_row})" for tab in monthly)
                    ws.cell(r, col, f'=SUM({refs})')
            else:
                for col in range(3, 7):
                    ws.cell(r, col, 0)
            ws.cell(r, 7, f'=IF(C{r}=0,"",ROUND(100*D{r}/C{r},2))')
            for col in range(3, last_col + 1):
                cell = ws.cell(r, col)
                cell.fill = PatternFill('solid', fgColor='F3F6F8' if r % 2 else 'FFFFFF')
                cell.font = Font(name='Calibri', size=11, color='203749', bold=col == 7)
                if col >= 8 and is_month:
                    cell.fill = PatternFill('solid', fgColor='F0F7FB')
            ws.cell(r, 7).number_format = '0.00"%"'
        if last_row >= 8:
            for col in range(3, 7):
                letter = get_column_letter(col)
                ws.cell(6, col, f'=SUM({letter}8:{letter}{last_row})')
            ws['G6'] = '=IF(C6=0,"",ROUND(100*D6/C6,2))'
        if daily and last_col >= 8 and last_row >= 8:
            area = f'H8:{get_column_letter(last_col)}{last_row}'
            if is_month:
                validation = DataValidation(type='list', formula1='"Present,Absent,OD"', allow_blank=True)
                validation.showErrorMessage = True
                validation.errorStyle = 'stop'
                validation.errorTitle = 'Invalid attendance status'
                validation.error = 'Select Present, Absent or OD.'
                validation.showInputMessage = True
                validation.promptTitle = 'Attendance status'
                validation.prompt = 'Select a status. Blank means not recorded.'
                ws.add_data_validation(validation)
                validation.add(area)
            for status, (fill, ink) in palette.items():
                ws.conditional_formatting.add(area, FormulaRule(formula=[f'H8="{status}"'],
                    fill=PatternFill('solid', fgColor=fill), font=Font(color=ink, bold=True)))
    return wb, filename


def build_history_workbook(data, *, editable=True):
    """Export a clean, print-friendly register; retain existing workbook formulas."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb, filename = _build_editable_register(data, editable=editable)
    # The older internal HTML viewer uses the numeric snapshot and existing cell layout.
    if not editable:
        return wb, filename
    ink, navy, teal = '183247', '17354B', '147D78'
    pale, muted, line = 'F1F5F8', '536B7B', 'DAE4E9'
    edge = Side(style='thin', color=line)

    def literal(ws, cell, value):
        ws[cell] = value
        if isinstance(value, str):
            ws[cell].data_type = 's'

    def strip(ws, region, value, *, bg='FFFFFF', fg=ink, size=11, bold=False, align='left', formula=False):
        from openpyxl.utils.cell import range_boundaries
        left, top, right, bottom = range_boundaries(region)
        for row in ws.iter_rows(min_row=top, max_row=bottom, min_col=left, max_col=right):
            for cell in row:
                cell.fill = PatternFill('solid', fgColor=bg)
        if left != right or top != bottom:
            ws.merge_cells(region)
        cell = ws.cell(top, left)
        if formula:
            cell.value = value
        else:
            literal(ws, cell.coordinate, value)
        cell.font = Font(name='Calibri', size=size, bold=bold, color=fg)
        cell.alignment = Alignment(horizontal=align, vertical='center', wrap_text=True, indent=1 if align=='left' else 0)
        cell.fill = PatternFill('solid', fgColor=bg)
        return cell

    for ws in wb.worksheets:
        overall = ws.title == 'Overall Attendance'
        period = ws.title == 'Selected Period'
        last_row, last_col = ws.max_row, ws.max_column
        department, year, section = ws['B2'].value, ws['D2'].value, ws['F2'].value
        batch, first, through = ws['B3'].value, ws['D3'].value, ws['F3'].value
        student_scope, subject = ws['B4'].value, ws['D4'].value
        warning = ws['A5'].value if 'invalid record' in str(ws['A5'].value) else None
        context = f'{department}  |  Year {year}  |  Section {section}  |  Batch {batch}'
        dates = f'{first} to {through}' if first != 'No records' else f'No recorded attendance | Report through {through}'
        # Retain all data rows and every existing formula. Replace metadata only.
        for merged in list(ws.merged_cells.ranges):
            if merged.max_row <= 5:
                ws.unmerge_cells(str(merged))
        for row in ws.iter_rows(min_row=1, max_row=5, min_col=1, max_col=last_col):
            for cell in row:
                cell.value = None
                cell.fill = PatternFill('solid', fgColor='FFFFFF')
                cell.border = Border()
                cell.font = Font(name='Calibri', size=11, color=ink)
        for col, width in {'A':23,'B':32,'C':15,'D':13,'E':13,'F':13,'G':18}.items():
            ws.column_dimensions[col].width = width
        ws.sheet_view.showGridLines = False
        ws.sheet_view.zoomScale = 90
        ws.sheet_properties.tabColor = teal if overall else '54798B'
        ws.row_dimensions[1].height = 39
        ws.row_dimensions[2].height = 30
        ws.row_dimensions[3].height = 25
        ws.row_dimensions[4].height = 37
        ws.row_dimensions[5].height = 32
        if overall:
            # No vertical frozen divider in the compact summary.
            ws.freeze_panes = 'A8'
            strip(ws, 'A1:G1', 'EDUSPHERE  /  OVERALL ATTENDANCE', bg=navy, fg='FFFFFF', size=20, bold=True)
            strip(ws, 'A2:G2', f'{context}   •   {subject}   •   {dates}', bg=pale, size=11)
            metrics = [('A', 'STUDENTS', f'=COUNTA(A8:A{last_row})' if last_row>=8 else '=0', ink),
                       ('B', 'RECORDED', '=C6', ink), ('C', 'PRESENT', '=D6', '17613A'),
                       ('D', 'ABSENT', '=E6', 'A22626'), ('E', 'ON DUTY', '=F6', '1D4C87')]
            for col, label, value, color in metrics:
                strip(ws, f'{col}3:{col}3', label, bg='E6EEF2', fg=muted, size=10, bold=True, align='center')
                strip(ws, f'{col}4:{col}4', value, bg=pale, fg=color, size=22, bold=True, align='center', formula=True)
            strip(ws, 'F3:G3', 'ATTENDANCE RATE', bg='DCEFEB', fg='17613A', size=10, bold=True, align='center')
            metric = strip(ws, 'F4:G4', '=IF(C6=0,"",G6)', bg='E9F5F1', fg='17613A', size=24, bold=True, align='center', formula=True)
            metric.number_format = '0.00"%"'
            note = f'{student_scope}  •  Present / recorded; OD counted separately. Edit monthly tabs; changes stay in this report.'
            if warning:
                note = warning + ' | ' + note
                ws.row_dimensions[5].height = 46
            strip(ws, 'A5:G5', note, bg='FFF1D0' if warning else 'FFFFFF', fg='875B00' if warning else muted, size=10)
            # Class totals remain the formula source for KPI cells, not a second visible summary.
            ws.row_dimensions[6].hidden = True
        else:
            ws.freeze_panes = 'C8'
            strip(ws, 'A1:B1', 'EDUSPHERE  /  REGISTER', bg=navy, fg='FFFFFF', size=16, bold=True)
            strip(ws, 'C1:G1', ws.title.upper(), bg=navy, fg='FFFFFF', size=19, bold=True)
            strip(ws, 'A2:B2', f'{department}  |  Year {year} • Section {section}', bg=pale, bold=True)
            strip(ws, 'C2:G2', f'Batch {batch}  |  {dates}', bg=pale)
            strip(ws, 'A3:B3', subject, fg=muted)
            strip(ws, 'C3:G3', str(student_scope), fg=muted)
            strip(ws, 'A4:B4', 'Selected period • calculated' if period else 'Edit attendance in the date columns →', bg='E8F2F7', fg=ink, bold=True)
            strip(ws, 'C4:G4', 'Present / recorded • OD counted separately. Edits stay in this report.', bg='E8F2F7', fg=muted, size=10)
            strip(ws, 'A5:B5', warning or 'Blank means not recorded.', bg='FFF1D0' if warning else 'FFFFFF', fg='875B00' if warning else muted, size=10)
            strip(ws, 'C5:G5', 'Present  /  Absent  /  OD', fg=muted, size=10)
            if warning:
                ws.row_dimensions[5].height = 45
            if last_col >= 8:
                strip(ws, f'H1:{get_column_letter(last_col)}1', 'DAILY ATTENDANCE', bg=teal, fg='FFFFFF', size=15, bold=True, align='center')
                for col in range(8,last_col+1):
                    ws.column_dimensions[get_column_letter(col)].width = 14
            ws.row_dimensions[6].height = 26
        ws.row_dimensions[7].height = 29
        for cell in ws[7]:
            cell.fill = PatternFill('solid', fgColor=teal if cell.column >= 8 else navy)
            cell.font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
            cell.alignment = Alignment(horizontal='left' if cell.column<=2 else 'center', vertical='center', wrap_text=True, indent=1 if cell.column<=2 else 0)
        for r in range(8, last_row+1):
            ws.row_dimensions[r].height = 25
            for c in range(1,last_col+1):
                cell = ws.cell(r,c)
                cell.alignment = Alignment(horizontal='left' if c<=2 else 'center', vertical='center', wrap_text=c<=2, indent=1 if c<=2 else 0)
                cell.border = Border(bottom=edge)
                if c<8:
                    cell.fill = PatternFill('solid', fgColor='F2F6F8' if r%2 else 'FFFFFF')
                    cell.font = Font(name='Calibri', size=11, color=ink, bold=c in (2,7))
        # Existing conditional formatting, data validation, formulas and filters remain intact.
    return wb, filename



@attendance_management.get('/history/export')
def export_history():
    wb, name = build_history_workbook(request.args)
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True,
                     download_name=name,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


# Render the exact same workbook data as the optional XLSX download.
# No external services, uploads or client-side spreadsheet dependencies.
WORKBOOK_PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ title }} | EduSphere</title>
<style>
*{box-sizing:border-box}body{margin:0;font:14px system-ui,sans-serif;color:#20332b;background:#f4f7f5}header{background:#185c37;color:white;padding:15px 24px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}header strong{font-size:19px}header a{margin-left:auto;color:#185c37;background:white;border-radius:5px;padding:9px 15px;text-decoration:none;font-weight:600}main{padding:20px;max-width:100%}h1{font-size:21px;margin:0 0 6px}p{color:#52635b;margin:0 0 18px}.tabs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}.tabs button{border:1px solid #bccdc1;background:white;border-radius:5px;padding:9px 13px;color:#254536;cursor:pointer;font:inherit}.tabs button[aria-selected=true]{background:#185c37;color:white;border-color:#185c37}.scroll{overflow:auto;background:white;border:1px solid #c6d4cb;max-height:72vh}table{border-collapse:separate;border-spacing:0;min-width:100%;width:max-content}td,th{padding:8px 13px;border-bottom:1px solid #dce5de;border-right:1px solid #dce5de;text-align:left;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere;max-width:420px}thead th{position:sticky;top:0;z-index:2;background:#edf2ee;color:#476052;text-align:center}tbody th{position:sticky;left:0;background:#edf2ee;color:#476052;min-width:46px;text-align:center;font-weight:400}tr.sheet-header td{background:#23613f;color:white;font-weight:600}.empty{padding:16px;color:#596b61}footer{padding:12px 20px;color:#52635b}button:focus-visible,a:focus-visible{outline:3px solid #e5a50a;outline-offset:2px}[hidden]{display:none!important}
</style></head><body>
<header><strong>EduSphere</strong><span>Attendance workbook</span><a href="{{ download_url }}" download>Download .xlsx</a></header>
<main><h1>{{ title }}</h1><p>Read-only spreadsheet view. To correct attendance, return to Attendance Management.</p>
<div class="tabs" role="tablist" aria-label="Workbook sheets">
{% for sheet in sheets %}<button type="button" role="tab" id="tab-{{ loop.index0 }}" aria-controls="sheet-{{ loop.index0 }}" aria-selected="{{ 'true' if loop.first else 'false' }}" tabindex="{{ '0' if loop.first else '-1' }}">{{ sheet.name }}</button>{% endfor %}
</div>
{% for sheet in sheets %}<section role="tabpanel" id="sheet-{{ loop.index0 }}" aria-labelledby="tab-{{ loop.index0 }}" {% if not loop.first %}hidden{% endif %}>
<div class="scroll" tabindex="0"><table aria-label="{{ sheet.name }}"><thead><tr><th scope="col">#</th>{% for col in sheet.columns %}<th scope="col">{{ col }}</th>{% endfor %}</tr></thead>
<tbody>{% for values in sheet.rows %}<tr{% if loop.index == sheet.header %} class="sheet-header"{% endif %}><th scope="row">{{ loop.index }}</th>{% for value in values %}<td>{{ value if value is not none else '' }}</td>{% endfor %}</tr>{% endfor %}</tbody></table></div>
</section>{% endfor %}</main><footer>Showing saved records for the authorized selection. Changes are not made in this viewer.</footer>
<script>
const tabs=Array.from(document.querySelectorAll('[role="tab"]'));
function showTab(index){tabs.forEach((tab,i)=>{const selected=i===index;tab.setAttribute('aria-selected',String(selected));tab.tabIndex=selected?0:-1;document.getElementById(tab.getAttribute('aria-controls')).hidden=!selected;});}
tabs.forEach((tab,i)=>{tab.addEventListener('click',()=>showTab(i));tab.addEventListener('keydown',e=>{let next;if(e.key==='ArrowRight')next=(i+1)%tabs.length;else if(e.key==='ArrowLeft')next=(i+tabs.length-1)%tabs.length;else if(e.key==='Home')next=0;else if(e.key==='End')next=tabs.length-1;else return;e.preventDefault();showTab(next);tabs[next].focus();});});
</script></body></html>'''


def show_workbook(wb, title, export_endpoint):
    from urllib.parse import urlencode
    from flask import render_template_string, url_for
    from openpyxl.utils import get_column_letter
    sheets = []
    for ws in wb.worksheets:
        sheets.append(dict(name=ws.title,
            columns=[get_column_letter(n) for n in range(1, ws.max_column + 1)],
            rows=list(ws.values),
            header=ws[ws.freeze_panes].row - 1 if ws.freeze_panes else 1))
    download_url = url_for(export_endpoint) + '?' + urlencode(request.args.to_dict(flat=True))
    return render_template_string(WORKBOOK_PAGE, title=title, sheets=sheets, download_url=download_url)


@attendance_management.get('/view')
def view_sheet():
    wb, _ = build_sheet_workbook(request.args)
    return show_workbook(wb, 'Daily attendance', 'attendance_management.export_sheet')


@attendance_management.get('/history/view')
def view_history():
    wb, _ = build_history_workbook(request.args, editable=False)
    return show_workbook(wb, 'Attendance history', 'attendance_management.export_history')

# Native Google Sheets export: one authorized snapshot per explicit request.
# No OAuth tokens are persisted; Google account consent is independent of EduSphere login.
GOOGLE_DRIVE_SCOPE = 'https://www.googleapis.com/auth/drive.file'
GOOGLE_CALLBACK_PATH = '/api/faculty/attendance/manage/google/callback'


def google_settings():
    import os
    from urllib.parse import urlsplit
    client_id = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
    secret = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()
    uri = os.environ.get('GOOGLE_REDIRECT_URI', 'http://127.0.0.1:5000' + GOOGLE_CALLBACK_PATH).strip()
    parsed = urlsplit(uri)
    if (not client_id or not secret or parsed.path != GOOGLE_CALLBACK_PATH or
            parsed.query or parsed.fragment or parsed.username or parsed.password or
            not parsed.hostname or (parsed.scheme != 'https' and not
            (parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')))):
        raise RequestError('Google Sheets is not configured. Set the Google OAuth credentials and callback URI in the local .env file.', 503)
    return client_id, secret, uri


def google_json(url, data=None, headers=None):
    import json
    from urllib.request import Request, urlopen
    req = Request(url, data=data, headers=headers or {})
    with urlopen(req, timeout=40) as response:
        return json.loads(response.read(1024 * 1024))


def begin_google_export(kind):
    import base64, hashlib, secrets, time
    from flask import redirect
    from urllib.parse import urlencode
    client_id, _, uri = google_settings()
    # Only allow the configured origin, so the OAuth callback retains the same login cookie.
    if request.url_root.rstrip('/') != uri[:-len(GOOGLE_CALLBACK_PATH)]:
        raise RequestError('Open EduSphere using the same origin as GOOGLE_REDIRECT_URI (for local development use http://127.0.0.1:5000).')
    fields = ('department_id', 'academic_year', 'section', 'batch', 'subject_id')
    if kind == 'daily':
        fields += ('attendance_date',)
    else:
        fields += ('start_date', 'end_date', 'search')
    selection = {k: request.args[k] for k in fields if k in request.args}
    # Validate exact current class/subject authorization before starting OAuth.
    if kind == 'period_history':
        from routes.period_exports import authorized_period_report
        authorized_period_report(selection)
    else:
        scope({**selection, 'attendance_date': selection.get('attendance_date', date.today().isoformat())})
    if kind == 'history' and any(k in selection for k in ('start_date', 'end_date', 'search')):
        history_report(selection)  # Validate date range, search, and current roster before OAuth.
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('ascii')).digest()).rstrip(b'=').decode('ascii')
    session['attendance_google_pending'] = dict(state=state, verifier=verifier, uid=session['user_id'],
        started=int(time.time()), kind=kind, selection=selection)
    params = dict(client_id=client_id, redirect_uri=uri, response_type='code',
                  scope=GOOGLE_DRIVE_SCOPE, prompt='select_account consent', access_type='online',
                  state=state, code_challenge=challenge, code_challenge_method='S256')
    response = redirect('https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(params))
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@attendance_management.get('/google')
def open_google_daily():
    return begin_google_export('daily')


@attendance_management.get('/history/google')
def open_google_history():
    return begin_google_export('history')


@attendance_management.get('/google/callback')
def finish_google_export():
    import hmac, json, re, secrets, time
    from flask import redirect
    from urllib.error import HTTPError, URLError
    from urllib.parse import urlencode
    pending = session.get('attendance_google_pending')
    state = request.args.get('state', '')
    if (not isinstance(pending, dict) or not state or
            not hmac.compare_digest(state, pending.get('state', '')) or
            pending.get('uid') != session['user_id'] or
            not 0 <= time.time() - pending.get('started', 0) <= 600):
        raise RequestError('Google authorization expired or did not match this session. Return to attendance and try again.')
    session.pop('attendance_google_pending', None)
    if request.args.get('error') or not request.args.get('code'):
        raise RequestError('Google authorization was cancelled. No workbook was uploaded.')
    client_id, secret, uri = google_settings()
    # Rebuild using the current permissions and data, never trust client-provided workbook bytes.
    if pending['kind'] == 'period_history':
        from routes.period_exports import build_period_workbook, authorized_period_report
        wb, name = build_period_workbook(authorized_period_report(pending['selection']))
    elif pending['kind'] == 'history':
        wb, name = build_history_workbook(pending['selection'])
    else:
        wb, name = build_sheet_workbook(pending['selection'])
    buffer = BytesIO()
    wb.save(buffer)
    content = buffer.getvalue()
    if len(content) > 5 * 1024 * 1024:
        raise RequestError('Workbook is too large for this Google export. Use the XLSX download instead.', 413)
    try:
        token_data = google_json('https://oauth2.googleapis.com/token', urlencode(dict(
            code=request.args['code'], client_id=client_id, client_secret=secret,
            redirect_uri=uri, grant_type='authorization_code', code_verifier=pending['verifier'])).encode('ascii'),
            {'Content-Type':'application/x-www-form-urlencoded'})
        token = token_data.get('access_token')
        if not token or GOOGLE_DRIVE_SCOPE not in token_data.get('scope', '').split():
            raise RequestError('Google Drive file permission was not granted. No workbook was uploaded.', 403)
        auth_header = {'Authorization': 'Bearer ' + token}
        account = google_json('https://www.googleapis.com/drive/v3/about?' + urlencode({'fields':'user(emailAddress)'}), headers=auth_header)
        email = account.get('user', {}).get('emailAddress', '')
        # Convert the existing XLSX to a native multi-tab Google Sheet in the selected account.
        boundary = 'edusphere_' + secrets.token_hex(24)
        meta = json.dumps({'name':'EduSphere - ' + name.removesuffix('.xlsx'),
                          'mimeType':'application/vnd.google-apps.spreadsheet'}).encode('utf-8')
        body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode() + meta +
                f'\r\n--{boundary}\r\nContent-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n'.encode() + content +
                f'\r\n--{boundary}--\r\n'.encode())
        result = google_json('https://www.googleapis.com/upload/drive/v3/files?' + urlencode({
            'uploadType':'multipart', 'fields':'id,mimeType', 'ignoreDefaultVisibility':'true'}), body,
            {**auth_header, 'Content-Type':f'multipart/related; boundary={boundary}'})
        file_id = result.get('id', '')
        if not re.fullmatch(r'[A-Za-z0-9_-]+', file_id) or result.get('mimeType') != 'application/vnd.google-apps.spreadsheet':
            raise RequestError('Google did not confirm the native spreadsheet. Check the selected Drive account before retrying.', 502)
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError, KeyError):
        # Never log OAuth codes, secrets, tokens, response bodies or student data.
        raise RequestError('Google authorization or upload failed. Check the OAuth setup and selected Drive account before retrying; the local workbook is unchanged.', 502) from None
    url = f'https://docs.google.com/spreadsheets/d/{file_id}/edit'
    if email:
        url += '?' + urlencode({'authuser':email})
    response = redirect(url, code=303)
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response

