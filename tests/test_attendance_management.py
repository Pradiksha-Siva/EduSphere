"""Class-scoped attendance tests, using only the existing isolated SQLite helper."""
from datetime import date, time
from io import BytesIO
import unittest

from openpyxl import load_workbook
from extensions import db
from models import Attendance, ClassAdvisor, Department, Staff, Student, Subject, Timetable
from routes.attendance_management import AttendanceChange
from test_student_documents import isolated_app

ROOT = '/api/faculty/attendance/manage'


class AttendanceManagementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = isolated_app()

    def setUp(self):
        self.client = self.app.test_client()
        with self.app.app_context():
            self.assertEqual(str(db.engine.url), 'sqlite:///:memory:')
            self.addCleanup(db.engine.dispose)
            db.session.execute(db.text('PRAGMA foreign_keys=ON'))
            for model in (Department, Staff, Student, Subject, Timetable, ClassAdvisor, Attendance, AttendanceChange):
                model.__table__.create(db.session.connection())
            db.session.add(Department(department_id=1, department_code='TEST', department_name='Test'))
            db.session.flush()
            for uid in (10, 11):
                db.session.add(Staff(staff_id=uid, staff_name=f'Teacher {uid}', department_id=1, password_hash='!'))
            db.session.flush()
            for sid, section, batch in ((1, 'A', '2025'), (2, 'A', '2025'), (3, 'B', '2025'), (4, 'A', '2024')):
                db.session.add(Student(student_id=sid, first_name=f'Student {sid}', register_no=f'S{sid}',
                    department_id=1, year=2, semester=4, section=section, batch=batch, password_hash='!'))
            for section in ('A', 'B'):
                db.session.add(ClassAdvisor(staff_id=10, department_id=1, academic_year=2, section=section, batch='2025'))
            db.session.add(Subject(subject_id=1, subject_name='Course', subject_code='C1', department_id=1, semester=4, staff_id=11))
            db.session.flush()
            db.session.add(Timetable(staff_id=11, subject_id=1, department_id=1, academic_year=2,
                semester=4, section='A', day_of_week='Monday', period_number=1, start_time=time(9), end_time=time(10)))
            db.session.commit()
        self.login('faculty', 10)
        self.scope = dict(department_id=1, academic_year=2, section='A', batch='2025', attendance_date='2026-01-15')

    def login(self, role, uid):
        with self.client.session_transaction() as session:
            session.clear()
            session.update(user_role=role, user_id=uid)

    def sheet(self, **extra):
        return self.client.get(ROOT + '/sheet', query_string={**self.scope, **extra})

    def payload(self, **extra):
        scope = {**self.scope, **extra}
        response = self.client.get(ROOT + '/sheet', query_string=scope)
        self.assertEqual(response.status_code, 200)
        return {**scope, 'records': [dict(student_id=r['student_id'], version=r['version'], status='Present') for r in response.json['rows']]}

    def test_class_switch_and_unauthorized_batch(self):
        self.assertEqual(len(self.client.get(ROOT + '/classes').json), 2)
        self.assertEqual([r['student_id'] for r in self.sheet().json['rows']], [1, 2])
        self.assertEqual([r['student_id'] for r in self.sheet(section='B').json['rows']], [3])
        self.assertEqual(self.sheet(batch='2024').status_code, 403)
        self.login('student', 1)
        self.assertEqual(self.sheet().status_code, 403)
        self.assertEqual(self.client.get(ROOT + '/export', query_string=self.scope).status_code, 403)

    def test_upload_update_stale_and_export(self):
        self.assertEqual(self.sheet().json['status'], 'Pending')
        first = self.payload()
        self.assertEqual(self.client.post(ROOT + '/sheet', json=first).status_code, 201)
        self.assertEqual(self.sheet().json['status'], 'Uploaded')
        self.assertEqual(self.client.post(ROOT + '/sheet', json=first).status_code, 409)
        correction = self.payload()
        correction['records'][0]['status'] = 'Absent'
        self.assertEqual(self.client.patch(ROOT + '/sheet', json=correction).status_code, 200)
        self.assertEqual(self.sheet().json['status'], 'Updated')
        self.assertEqual(self.client.patch(ROOT + '/sheet', json=correction).status_code, 409)
        with self.app.app_context():
            self.assertEqual(Attendance.query.count(), 2)
            log = AttendanceChange.query.one()
            self.assertEqual((log.previous_status, log.new_status, log.changed_by), ('Present', 'Absent', 10))
        response = self.client.get(ROOT + '/export', query_string=self.scope)
        self.assertEqual(response.status_code, 200)
        wb = load_workbook(BytesIO(response.data))
        self.assertEqual(wb['Attendance']['C6'].value, 'Absent')
        self.assertEqual(wb['Correction history']['B2'].value, 'Present')
        self.assertEqual(wb['Correction history']['C2'].value, 'Absent')
        response.close()

    def test_subject_only_teacher(self):
        self.login('faculty', 11)
        self.assertEqual(self.client.get(ROOT + '/classes').json, [])
        self.assertEqual(self.sheet().status_code, 403)
        self.assertEqual(self.sheet(subject_id=1, section='B').status_code, 403)
        p = self.payload(subject_id=1)
        self.assertEqual(self.client.post(ROOT + '/sheet', json=p).status_code, 201)
        self.login('faculty', 10)
        self.assertEqual(self.sheet().json['status'], 'Pending')
        self.assertEqual(self.sheet(subject_id=1).status_code, 403)

    def test_invalid_and_cross_class_rows_rollback(self):
        payload = self.payload()
        payload['records'][1]['student_id'] = 3
        self.assertEqual(self.client.post(ROOT + '/sheet', json=payload).status_code, 403)
        payload = self.payload()
        payload['records'][1]['status'] = 'Unknown'
        self.assertEqual(self.client.post(ROOT + '/sheet', json=payload).status_code, 400)
        self.assertEqual(self.sheet().json['saved_count'], 0)

    def test_partial_legacy_upload_can_be_completed(self):
        with self.app.app_context():
            db.session.add(Attendance(student_id=1, attendance_date=date(2026, 1, 15), status='Absent', marked_by=10))
            db.session.commit()
        self.assertEqual(self.sheet().json['status'], 'Partially uploaded')
        p = self.payload()
        p['records'][0]['status'] = 'Absent'
        self.assertEqual(self.client.patch(ROOT + '/sheet', json=p).status_code, 200)
        self.assertEqual(self.sheet().json['status'], 'Updated')
        with self.app.app_context():
            self.assertEqual(Attendance.query.count(), 2)
            self.assertIsNone(AttendanceChange.query.one().previous_status)
    def history(self, **extra):
        query = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        query.update(start_date='2026-01-14', end_date='2026-01-16')
        query.update(extra)
        return self.client.get(ROOT + '/history', query_string=query)

    def test_history_range_and_missing_days(self):
        for day in ('2026-01-14', '2026-01-16'):
            self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(attendance_date=day)).status_code, 201)
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(section='B')).status_code, 201)
        data = self.history().json
        self.assertEqual([d['recorded'] for d in data['days']], [2, 0, 2])
        self.assertEqual([d['absent'] for d in data['days']], [0, 0, 0])
        self.assertEqual(data['days'][1]['status'], 'No records')
        self.assertEqual(data['days'][1]['unrecorded'], 2)
        self.assertEqual({r['student_id'] for r in data['records']}, {1, 2})
        self.assertEqual(self.history(search='S1').json['student_count'], 1)
        self.assertEqual(len(self.history(search='S1').json['records']), 2)
        self.assertEqual(self.history(search='missing').json['records'], [])

    def test_history_permissions_and_dates(self):
        self.assertEqual(self.history(batch='2024').status_code, 403)
        self.assertEqual(self.history(start_date='invalid').status_code, 400)
        self.assertEqual(self.history(end_date='2026-01-01').status_code, 400)
        self.assertEqual(self.history(end_date='2026-10-01').status_code, 400)
        self.login('faculty', 11)
        self.assertEqual(self.history().status_code, 403)
        self.assertEqual(self.history(subject_id=1, section='B').status_code, 403)
        self.assertEqual(self.history(subject_id=1).status_code, 200)
        self.login('student', 1)
        self.assertEqual(self.history().status_code, 403)
        self.assertEqual(self.client.get(ROOT + '/history/export', query_string=self.scope).status_code, 403)

    def test_history_subject_separation_and_corrections(self):
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload()).status_code, 201)
        p = self.payload(); p['records'][0]['status'] = 'Absent'
        self.assertEqual(self.client.patch(ROOT + '/sheet', json=p).status_code, 200)
        self.assertEqual(self.history().json['days'][1]['absent'], 1)
        self.login('faculty', 11)
        self.assertEqual(self.history(subject_id=1).json['records'], [])
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(subject_id=1)).status_code, 201)
        self.assertEqual(self.history(subject_id=1).json['days'][1]['present'], 2)

    def test_history_excel_filter(self):
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload()).status_code, 201)
        query = {**self.scope, 'start_date':'2026-01-14', 'end_date':'2026-01-16', 'search':'S1'}
        response = self.client.get(ROOT + '/history/export', query_string=query)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        wb = load_workbook(BytesIO(response.data))
        self.assertEqual(wb.sheetnames, ['Overall Attendance', 'January 2026', 'Selected Period'])
        self.assertEqual(wb['January 2026']['H7'].value, '2026-01-15')
        self.assertEqual(wb['January 2026']['D8'].value, '=COUNTIF(H8:H8,"Present")')
        self.assertEqual(wb['January 2026']['A8'].value, 'S1')
        self.assertEqual(wb['January 2026'].max_row, 8)
        snap = self._professional_snapshot(response.request.path, response.request.query_string)
        self.assertEqual(snap['January 2026']['D8'].value, 1)
        self.assertEqual(snap['Selected Period']['D8'].value, 1)
        response.close()

    def test_class_history_without_date_filters(self):
        query = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        response = self.client.get(ROOT + '/history', query_string=query)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['days'], [])
        for day in ('2025-08-01', '2026-01-15'):
            self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(attendance_date=day)).status_code, 201)
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(section='B')).status_code, 201)
        result = self.client.get(ROOT + '/history', query_string=query).json
        self.assertEqual([d['date'] for d in result['days']], ['2025-08-01', '2026-01-15'])
        self.assertEqual({r['student_id'] for r in result['records']}, {1, 2})
        self.assertEqual(len(result['records']), 4)
        self.assertEqual(self.client.get(ROOT + '/history', query_string={**query, 'batch':'2024'}).status_code, 403)
        self.assertEqual(self.client.get(ROOT + '/history', query_string={**query, 'start_date':'2025-08-01'}).status_code, 400)
        response = self.client.get(ROOT + '/history/export', query_string=query)
        self.assertEqual(response.status_code, 200)
        wb = load_workbook(BytesIO(response.data))
        self.assertEqual(wb.sheetnames, ['Overall Attendance', 'August 2025', 'January 2026'])
        self.assertEqual(wb['Overall Attendance']['C6'].value, '=SUM(C8:C9)')
        self.assertIn("SUMIF('August 2025'!", wb['Overall Attendance']['C8'].value)
        self.assertIn("SUMIF('January 2026'!", wb['Overall Attendance']['C8'].value)
        self.assertEqual(wb['January 2026'].max_row, 9)
        snap = self._professional_snapshot(response.request.path, response.request.query_string)
        self.assertEqual(snap['Overall Attendance']['C6'].value, 4)
        self.assertEqual(snap['Overall Attendance']['D6'].value, 4)
        self.assertEqual(snap['Overall Attendance']['G6'].value, 100.0)
        response.close()
        self.login('faculty', 11)
        self.assertEqual(self.client.get(ROOT + '/history', query_string=query).status_code, 403)
        self.assertEqual(self.client.get(ROOT + '/history', query_string={**query, 'subject_id':1}).json['records'], [])

    def test_legacy_leave_is_absent_in_attendance_views(self):
        with self.app.app_context():
            db.session.add(Attendance(student_id=1, attendance_date=date(2026, 1, 15), status='Leave', marked_by=10))
            db.session.commit()
        self.assertEqual(self.sheet().json['rows'][0]['status'], 'Absent')
        query = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        report = self.client.get(ROOT + '/history', query_string=query).json
        self.assertEqual(report['days'][0]['absent'], 1)
        self.assertNotIn('leave', report['days'][0])
        self.assertEqual(report['records'][0]['status'], 'Absent')
        for endpoint, params, tab, cell in (
            ('/export', self.scope, 'Attendance', 'C6'),
            ('/history/export', query, 'January 2026', 'H8'),
        ):
            response = self.client.get(ROOT + endpoint, query_string=params)
            self.assertEqual(response.status_code, 200)
            wb = load_workbook(BytesIO(response.data))
            self.assertEqual(wb[tab][cell].value, 'Absent')
            if endpoint == '/history/export':
                self.assertNotIn('Leave', [c.value for c in wb['Overall Attendance'][7]])
            response.close()
        payload = self.payload()
        payload['records'][0]['status'] = 'Absent'
        self.assertEqual(self.client.patch(ROOT + '/sheet', json=payload).status_code, 200)
        with self.app.app_context():
            self.assertEqual(Attendance.query.filter_by(student_id=1).one().status, 'Leave')
        self.login('student', 1)
        self.assertEqual(self.client.get('/api/attendance').json['records'][0]['status'], 'Absent')

    def test_new_leave_attendance_is_rejected(self):
        payload = self.payload()
        payload['records'][0]['status'] = 'Leave'
        self.assertEqual(self.client.post(ROOT + '/sheet', json=payload).status_code, 400)
        legacy = {k: v for k, v in payload.items() if k != 'records'}
        legacy['records'] = [{'student_id': 1, 'status': 'Leave'}]
        self.assertEqual(self.client.post('/api/faculty/attendance/overall', json=legacy).status_code, 400)
        self.assertEqual(self.sheet().json['saved_count'], 0)

    def test_browser_workbooks_and_downloads(self):
        payload = self.payload()
        payload['records'][0]['status'] = 'Absent'
        self.assertEqual(self.client.post(ROOT + '/sheet', json=payload).status_code, 201)
        for path, params, tab in (
            ('/view', self.scope, 'Correction history'),
            ('/history/view', {k:v for k,v in self.scope.items() if k != 'attendance_date'}, 'Overall Attendance'),
        ):
            response = self.client.get(ROOT + path, query_string=params)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.content_type.startswith('text/html'))
            self.assertNotIn('Content-Disposition', response.headers)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            html = response.get_data(as_text=True)
            for value in ('Student 1', 'Absent', 'Download .xlsx', tab):
                self.assertIn(value, html)
            self.assertIn('role="tablist"', html)
            self.assertNotIn('Student 3', html)
            self.assertEqual(self.client.get(ROOT + path, query_string={**params, 'batch':'2024'}).status_code, 403)
        self.login('student', 1)
        for path in ('/view', '/history/view'):
            self.assertEqual(self.client.get(ROOT + path, query_string=self.scope).status_code, 403)

    def test_workbook_view_escapes_student_names(self):
        with self.app.app_context():
            student = db.session.get(Student, 1)
            student.first_name = '<script>alert(1)</script>'
            db.session.commit()
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload()).status_code, 201)
        for path in ('/view', '/history/view'):
            response = self.client.get(ROOT + path, query_string=self.scope)
            self.assertEqual(response.status_code, 200)
            html = response.get_data(as_text=True)
            self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)
            self.assertNotIn('<script>alert(1)</script>', html)
    def _professional_snapshot(self, path, query):
        from flask import request, session
        from routes.attendance_management import build_history_workbook
        with self.app.test_request_context(path, query_string=query.decode('ascii') if isinstance(query, bytes) else query):
            session.update(user_role='faculty', user_id=10)
            wb, _ = build_history_workbook(request.args, editable=False)
            return wb

    def test_professional_editable_workbook(self):
        for day, status in (('2025-12-31','Present'), ('2026-01-15','Absent'), ('2026-01-16','OD')):
            payload = self.payload(attendance_date=day)
            payload['records'][0]['status'] = status
            self.assertEqual(self.client.post(ROOT + '/sheet', json=payload).status_code, 201)
        params = {k:v for k,v in self.scope.items() if k != 'attendance_date'}
        response = self.client.get(ROOT + '/history/export', query_string={**params,
            'start_date':'2026-01-15','end_date':'2026-01-16'})
        self.assertEqual(response.status_code, 200)
        wb = load_workbook(BytesIO(response.data))
        overall, jan, selected = wb['Overall Attendance'], wb['January 2026'], wb['Selected Period']
        self.assertEqual(wb.sheetnames, ['Overall Attendance','December 2025','January 2026','Selected Period'])
        self.assertIn('Test', overall['A2'].value)
        self.assertEqual(overall['A8'].value, 'S1')
        self.assertIn("SUMIF('December 2025'!", overall['C8'].value)
        self.assertIn("SUMIF('January 2026'!", overall['C8'].value)
        self.assertEqual(jan['D8'].value, '=COUNTIF(H8:I8,"Present")')
        self.assertEqual(jan['H8'].value, 'Absent')
        self.assertEqual(jan['I8'].value, 'OD')
        self.assertIn('ROUND(100*D8/C8,2)', overall['G8'].value)
        self.assertEqual(len(jan.data_validations.dataValidation), 1)
        self.assertEqual(jan.data_validations.dataValidation[0].formula1, '"Present,Absent,OD"')
        self.assertEqual(str(jan.data_validations.dataValidation[0].sqref), 'H8:I9')
        self.assertEqual(len(overall.data_validations.dataValidation), 0)
        self.assertEqual(len(selected.data_validations.dataValidation), 0)
        self.assertIn("'January 2026'!$H$8:$H$9", selected['H8'].value)
        self.assertTrue(len(jan.conditional_formatting))
        self.assertEqual(overall.freeze_panes, 'A8')
        self.assertTrue(overall.row_dimensions[6].hidden)
        self.assertEqual(overall['F4'].value, '=IF(C6=0,"",G6)')
        self.assertEqual(overall['A6'].value, 'Class total  |  2 students')
        response.close()

    def test_monthly_workbook_and_overall_totals(self):
        for day, statuses in (('2025-12-31', ('Present', 'Absent')),
                              ('2026-01-15', ('OD', 'Present')),
                              ('2026-01-16', ('Present', 'Present'))):
            payload = self.payload(attendance_date=day)
            for record, status in zip(payload['records'], statuses):
                record['status'] = status
            self.assertEqual(self.client.post(ROOT + '/sheet', json=payload).status_code, 201)
        # Other class data and future dates cannot inflate the report through today.
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(section='B')).status_code, 201)
        self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(attendance_date='9999-01-01')).status_code, 201)
        params = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        response = self.client.get(ROOT + '/history/export', query_string=params)
        self.assertEqual(response.status_code, 200)
        wb = load_workbook(BytesIO(response.data))
        wb = self._professional_snapshot(response.request.path, response.request.query_string)
        self.assertEqual(wb.sheetnames, ['Overall Attendance', 'December 2025', 'January 2026'])
        overall = wb['Overall Attendance']
        self.assertEqual([c.value for c in overall[8]][2:7], [3, 2, 0, 1, 66.67])
        self.assertEqual([c.value for c in overall[9]][2:7], [3, 2, 1, 0, 66.67])
        self.assertEqual([c.value for c in overall[6]][2:7], [6, 4, 1, 1, 66.67])
        jan = wb['January 2026']
        self.assertEqual([c.value for c in jan[7]][7:], ['2026-01-15', '2026-01-16'])
        self.assertEqual([c.value for c in jan[8]][7:], ['OD', 'Present'])
        self.assertEqual(jan.freeze_panes, 'C8')
        response.close()
        html = self.client.get(ROOT + '/history/view', query_string=params).get_data(as_text=True)
        for value in ('Overall Attendance', 'December 2025', 'January 2026', 'Download .xlsx'):
            self.assertIn(value, html)
        self.assertNotIn('9999-01-01', html)
        self.assertEqual(self.client.get(ROOT + '/history/view', query_string={**params, 'batch':'2024'}).status_code, 403)

    def test_monthly_workbook_missing_entries_and_empty_roster_history(self):
        params = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        response = self.client.get(ROOT + '/history/export', query_string=params)
        wb = load_workbook(BytesIO(response.data))
        wb = self._professional_snapshot(response.request.path, response.request.query_string)
        self.assertEqual(wb.sheetnames, ['Overall Attendance'])
        self.assertEqual(wb.active['C8'].value, 0)
        self.assertIsNone(wb.active['G8'].value)
        response.close()
        with self.app.app_context():
            db.session.add(Attendance(student_id=1, attendance_date=date(2026, 1, 15), status='Leave', marked_by=10))
            db.session.commit()
        response = self.client.get(ROOT + '/history/export', query_string=params)
        wb = load_workbook(BytesIO(response.data))
        wb = self._professional_snapshot(response.request.path, response.request.query_string)
        self.assertEqual(wb['January 2026']['H8'].value, 'Absent')
        self.assertIsNone(wb['January 2026']['H9'].value)
        self.assertEqual(wb.active['E9'].value, 0)
        self.assertIsNone(wb.active['G9'].value)
        response.close()

    def test_workbook_formatting_and_invalid_status_warning(self):
        with self.app.app_context():
            db.session.add(Attendance(student_id=1, attendance_date=date(2026, 1, 15), status=None, marked_by=10))
            db.session.add(Attendance(student_id=2, attendance_date=date(2026, 1, 15), status='OD', marked_by=10))
            db.session.commit()
        params = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        response = self.client.get(ROOT + '/history/export', query_string=params)
        self.assertEqual(response.status_code, 200)
        wb = load_workbook(BytesIO(response.data))
        wb = self._professional_snapshot(response.request.path, response.request.query_string)
        overall, jan = wb['Overall Attendance'], wb['January 2026']
        self.assertEqual(overall.max_column, 7)
        self.assertNotIn('Unknown', [c.value for c in overall[7]])
        self.assertIn('1 invalid record', overall['A5'].value)
        self.assertEqual(overall['C8'].value, 1)
        self.assertEqual(overall['G8'].value, 0)
        self.assertEqual(jan['H8'].value, 'Unknown')
        self.assertEqual(jan['H9'].value, 'OD')
        self.assertEqual(jan['H9'].fill.fgColor.rgb[-6:], 'E1EEFC')
        self.assertEqual(overall['G8'].number_format, '0.00"%"')
        self.assertEqual(overall.freeze_panes, 'C8')
        response.close()

    def test_google_history_export_keeps_calendar_range_and_student_search(self):
        from unittest.mock import patch
        from urllib.parse import urlsplit, parse_qs
        params = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        selection = {**params, 'start_date': '2026-01-15', 'end_date': '2026-01-16', 'search': 'Student 1'}
        with patch('routes.attendance_management.google_settings', return_value=(
                'test-client', 'test-secret', 'http://localhost/api/faculty/attendance/manage/google/callback')):
            response = self.client.get(ROOT + '/history/google', query_string=selection)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(urlsplit(response.location).hostname, 'accounts.google.com')
            self.assertIn('select_account', parse_qs(urlsplit(response.location).query)['prompt'][0])
            with self.client.session_transaction() as sess:
                pending = sess['attendance_google_pending']
                self.assertEqual(pending['kind'], 'history')
                self.assertEqual(pending['selection']['start_date'], '2026-01-15')
                self.assertEqual(pending['selection']['end_date'], '2026-01-16')
                self.assertEqual(pending['selection']['search'], 'Student 1')
            self.assertEqual(self.client.get(ROOT + '/history/google', query_string={**selection, 'batch':'2024'}).status_code, 403)
            self.assertEqual(self.client.get(ROOT + '/history/google', query_string={**selection, 'end_date':'2026-08-01'}).status_code, 400)

    def test_calendar_range_export_filters_name_and_register_number(self):
        for day in ('2026-01-14', '2026-01-15', '2026-01-16'):
            self.assertEqual(self.client.post(ROOT + '/sheet', json=self.payload(attendance_date=day)).status_code, 201)
        params = {k: v for k, v in self.scope.items() if k != 'attendance_date'}
        for term in ('student 1', 'S1'):
            response = self.client.get(ROOT + '/history/export', query_string={**params,
                'start_date':'2026-01-15', 'end_date':'2026-01-16', 'search':term})
            self.assertEqual(response.status_code, 200)
            wb = load_workbook(BytesIO(response.data))
            wb = self._professional_snapshot(response.request.path, response.request.query_string)
            self.assertEqual(wb.sheetnames, ['Overall Attendance','January 2026','Selected Period'])
            self.assertEqual(wb.active['A8'].value, 'S1')
            self.assertEqual(wb.active['C8'].value, 3)
            self.assertEqual(wb.active.max_row, 8)
            self.assertIn('2026-01-14', [c.value for c in wb['January 2026'][7]])
            self.assertNotIn('2026-01-14', [c.value for c in wb['Selected Period'][7]])
            self.assertEqual(wb['Selected Period']['C8'].value, 2)
            self.assertEqual(wb['January 2026']['C8'].value, 3)
            response.close()

