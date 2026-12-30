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
