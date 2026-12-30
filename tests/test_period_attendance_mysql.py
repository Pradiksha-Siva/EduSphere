"""Isolated MySQL 8 integration tests for migrations, constraints & concurrency."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import unittest

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from extensions import db
from models import (
    AcademicPlanSession,
    AcademicPlanSubject,
    Attendance,
    AttendanceChange,
    AttendanceSession,
    ClassAdvisor,
    Department,
    PeriodAttendance,
    PeriodAttendanceChange,
    Staff,
    Student,
    Subject,
    Timetable,
)
from phase4_mysql import private_app

ROOT_DIR = Path(__file__).resolve().parents[1]
PERIOD_API = "/api/faculty/attendance/periods"
TODAY = date.today()
LAST_MONDAY = TODAY - timedelta(days=TODAY.weekday() or 7)


class PeriodAttendanceMySQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = private_app()
        cls.app = server.__enter__()
        cls.addClassCleanup(server.__exit__, None, None, None)
        with cls.app.app_context():
            db.session.add(Department(department_id=1, department_name="AI & DS", department_code="AIDS"))
            db.session.flush()
            db.session.add(Staff(staff_id=10, staff_name="Teacher", department_id=1, password_hash="!"))
            db.session.flush()
            db.session.add(ClassAdvisor(staff_id=10, department_id=1, academic_year=1, section="A", batch="2026-2030"))
            db.session.add_all([
                Student(student_id=1, register_no="R1", first_name="One", department_id=1, year=1, semester=2, section="A", batch="2026-2030", password_hash="!"),
                Student(student_id=2, register_no="R2", first_name="Two", department_id=1, year=1, semester=2, section="A", batch="2026-2030", password_hash="!"),
            ])
            db.session.add(Subject(subject_id=1, subject_code="S1", subject_name="Sub 1", department_id=1, semester=2, staff_id=10))
            db.session.flush()
            db.session.add(Timetable(
                timetable_id=1, department_id=1, academic_year=1, semester=2, section="A",
                day_of_week="Monday", period_number=1, start_time=time(9), end_time=time(10),
                subject_id=1, staff_id=10,
            ))
            db.session.flush()
            db.session.add(AcademicPlanSubject(subject_id=1, proposal_ref="P1", subject_type="Theory", teaching_unit="AIDS"))
            db.session.add(AcademicPlanSession(timetable_id=1, group_ref="G1", session_ref="G1-P1"))
            # Legacy rows to prove migrations never alter or lose historical data.
            att = Attendance(student_id=1, subject_id=None, attendance_date=LAST_MONDAY, status="Present", marked_by=10)
            db.session.add(att)
            db.session.flush()
            db.session.add(AttendanceChange(
                attendance_id=att.attendance_id, previous_status="OD", new_status="Present",
                changed_by=10, changed_at=datetime.now(timezone.utc).replace(tzinfo=None),
            ))
            db.session.commit()

    def test_additive_migrations_idempotent_and_preserve_legacy_data(self):
        with self.app.app_context():
            before_att = db.session.execute(
                text("SELECT attendance_id, student_id, subject_id, attendance_date, status, marked_by FROM attendance ORDER BY attendance_id")
            ).fetchall()
            before_chg = db.session.execute(
                text("SELECT change_id, attendance_id, previous_status, new_status, changed_by FROM attendance_change ORDER BY change_id")
            ).fetchall()
            # Run migrations 002 and 003 TWICE on the isolated MySQL 8 database.
            for _ in range(2):
                for fname in ("002_academic_plan.sql", "003_period_attendance.sql"):
                    sql = (ROOT_DIR / "migrations" / fname).read_text(encoding="utf-8")
                    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
                    for stmt in [s.strip() for s in "\n".join(lines).split(";") if s.strip()]:
                        db.session.execute(text(stmt))
                db.session.commit()
            after_att = db.session.execute(
                text("SELECT attendance_id, student_id, subject_id, attendance_date, status, marked_by FROM attendance ORDER BY attendance_id")
            ).fetchall()
            after_chg = db.session.execute(
                text("SELECT change_id, attendance_id, previous_status, new_status, changed_by FROM attendance_change ORDER BY change_id")
            ).fetchall()
            self.assertEqual(before_att, after_att)
            self.assertEqual(before_chg, after_chg)

    def test_mysql_unique_check_and_composite_fk_constraints(self):
        with self.app.app_context():
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            # Invalid duration_minutes must fail CHECK in MySQL 8 (errno 3819).
            db.session.add(AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(9), end_time=time(10), duration_minutes=0,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            ))
            with self.assertRaises((IntegrityError, OperationalError)) as ctx:
                db.session.flush()
            self.assertIn("ck_att_session_duration_range", str(ctx.exception))
            db.session.rollback()

            # Invalid end_time <= start_time must fail CHECK in MySQL 8 (errno 3819).
            db.session.add(AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(10), end_time=time(9), duration_minutes=60,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            ))
            with self.assertRaises((IntegrityError, OperationalError)) as ctx:
                db.session.flush()
            self.assertIn("ck_att_session_time_order", str(ctx.exception))
            db.session.rollback()

            # Duplicate logical class/date/period must fail UNIQUE (errno 1062).
            s1 = AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(9), end_time=time(10), duration_minutes=60,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            )
            db.session.add(s1)
            db.session.flush()
            s2 = AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(9), end_time=time(10), duration_minutes=60,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            )
            db.session.add(s2)
            with self.assertRaises(IntegrityError):
                db.session.flush()
            db.session.rollback()

            # Verify composite FK fk_pac_record_session and ck_pac_change_type_prev in MySQL 8.
            sa = AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(9), end_time=time(10), duration_minutes=60,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            )
            sb = AttendanceSession(
                session_date=LAST_MONDAY - timedelta(days=14), timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(9), end_time=time(10), duration_minutes=60,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            )
            db.session.add_all([sa, sb])
            db.session.flush()
            pa = PeriodAttendance(
                session_id=sa.session_id, student_id=1, status="Present",
                row_version=1, marked_by=10, marked_at=now,
            )
            db.session.add(pa)
            db.session.flush()
            db.session.add(PeriodAttendanceChange(
                period_attendance_id=pa.period_attendance_id, session_id=sb.session_id,
                change_type="Update", previous_status="Present", new_status="Absent",
                changed_by=10, changed_at=now,
            ))
            with self.assertRaises(IntegrityError):
                db.session.flush()
            db.session.rollback()

            # Re-verify invalid change_type/previous_status in MySQL 8 (errno 3819).
            sa2 = AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=1, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=1, staff_id=10,
                period_number=1, start_time=time(9), end_time=time(10), duration_minutes=60,
                subject_type="Theory", created_by=10, created_at=now, updated_at=now,
            )
            db.session.add(sa2)
            db.session.flush()
            pa2 = PeriodAttendance(
                session_id=sa2.session_id, student_id=1, status="Present",
                row_version=1, marked_by=10, marked_at=now,
            )
            db.session.add(pa2)
            db.session.flush()
            db.session.add(PeriodAttendanceChange(
                period_attendance_id=pa2.period_attendance_id, session_id=sa2.session_id,
                change_type="Update", previous_status=None, new_status="Absent",
                changed_by=10, changed_at=now,
            ))
            with self.assertRaises((IntegrityError, OperationalError)) as ctx:
                db.session.flush()
            self.assertIn("ck_pac_change_type_prev", str(ctx.exception))
            db.session.rollback()

    def test_concurrent_initial_submissions_only_one_succeeds(self):
        # Use a different past Monday so prior constraint test (rolled back) never collides.
        target_day = LAST_MONDAY - timedelta(days=7)
        payload = {
            "session_date": target_day.isoformat(),
            "mode": "timetable_id",
            "timetable_id": 1,
            "records": [
                {"timetable_id": 1, "student_id": 1, "status": "Present"},
                {"timetable_id": 1, "student_id": 2, "status": "Absent"},
            ],
        }

        def submit(_):
            client = self.app.test_client()
            with client.session_transaction() as sess:
                sess.update(user_role="faculty", user_id=10)
            resp = client.post(PERIOD_API + "/sheet", json=payload)
            code = resp.status_code
            resp.close()
            return code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(submit, range(2)))

        self.assertEqual(statuses, [201, 409])
        with self.app.app_context():
            self.assertEqual(AttendanceSession.query.filter_by(session_date=target_day).count(), 1)
            self.assertEqual(PeriodAttendance.query.count(), 2)
            self.assertEqual(PeriodAttendanceChange.query.count(), 2)
