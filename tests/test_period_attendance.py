"""Comprehensive SQLite tests for period-wise subject attendance backend."""
from datetime import date, datetime, time, timedelta, timezone
import unittest
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError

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
from test_student_documents import isolated_app

ROOT = "/api/faculty/attendance/periods"
STUDENT_ROOT = "/api/attendance/periods"
# Always pick a recent past Monday so weekday == Monday and date <= today.
TODAY = date.today()
LAST_MONDAY = TODAY - timedelta(days=TODAY.weekday() or 7)
LAST_TUESDAY = LAST_MONDAY + timedelta(days=1)
NEXT_MONDAY = LAST_MONDAY + timedelta(days=7 if LAST_MONDAY + timedelta(days=7) > TODAY else 14)


class PeriodAttendanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = isolated_app()

    def setUp(self):
        self.client = self.app.test_client()
        with self.app.app_context():
            self.assertEqual(str(db.engine.url), "sqlite:///:memory:")
            self.addCleanup(db.engine.dispose)
            db.session.execute(db.text("PRAGMA foreign_keys=ON"))
            for model in (
                Department,
                Staff,
                Student,
                ClassAdvisor,
                Subject,
                Timetable,
                AcademicPlanSubject,
                AcademicPlanSession,
                Attendance,
                AttendanceChange,
                AttendanceSession,
                PeriodAttendance,
                PeriodAttendanceChange,
            ):
                model.__table__.create(db.session.connection())

            db.session.add_all([
                Department(department_id=1, department_code="AIDS", department_name="AI & DS"),
                Department(department_id=2, department_code="AIML", department_name="AI & ML"),
                Department(department_id=3, department_code="MATH", department_name="Mathematics"),
            ])
            db.session.flush()
            db.session.add_all([
                Staff(staff_id=10, staff_name="Math Prof", department_id=3, password_hash="!"),
                Staff(staff_id=11, staff_name="Lab Prof", department_id=1, password_hash="!"),
                Staff(staff_id=12, staff_name="Advisor Prof", department_id=1, password_hash="!"),
            ])
            db.session.flush()
            # Unambiguous single batch per (dept, year, section).
            db.session.add_all([
                ClassAdvisor(staff_id=12, department_id=1, academic_year=1, section="A", batch="2026-2030"),
                ClassAdvisor(staff_id=12, department_id=1, academic_year=1, section="B", batch="2026-2030"),
                ClassAdvisor(staff_id=12, department_id=2, academic_year=1, section="A", batch="2026-2030"),
                ClassAdvisor(staff_id=12, department_id=2, academic_year=1, section="B", batch="2026-2030"),
            ])
            # 2 students per section = 8 students total across 2 departments x 2 sections.
            sid = 1
            for dept in (1, 2):
                for sec in ("A", "B"):
                    for _ in range(2):
                        db.session.add(Student(
                            student_id=sid,
                            register_no=f"D{dept}{sec}{sid:02d}",
                            first_name=f"Student{sid}",
                            department_id=dept,
                            year=1,
                            semester=2,
                            section=sec,
                            batch="2026-2030",
                            password_hash="!",
                        ))
                        sid += 1

            # Cross-dept combined Theory (2 distinct subject_ids, same subject_name) taught by staff 10.
            db.session.add_all([
                Subject(subject_id=101, subject_code="MA201-AIDS", subject_name="Calculus", semester=2, department_id=1, staff_id=10),
                Subject(subject_id=102, subject_code="MA201-AIML", subject_name="Calculus", semester=2, department_id=2, staff_id=10),
                # 2-period Lab block for AIDS Sec A taught by staff 11.
                Subject(subject_id=201, subject_code="AD202L", subject_name="Python Lab", semester=2, department_id=1, staff_id=11),
                # Standalone Theory for AIDS Sec A taught by staff 11.
                Subject(subject_id=202, subject_code="AD203", subject_name="Data Structures", semester=2, department_id=1, staff_id=11),
            ])
            db.session.flush()
            db.session.add_all([
                AcademicPlanSubject(subject_id=101, proposal_ref="P001", subject_type="Theory", teaching_unit="MATH"),
                AcademicPlanSubject(subject_id=102, proposal_ref="P002", subject_type="Theory", teaching_unit="MATH"),
                AcademicPlanSubject(subject_id=201, proposal_ref="P003", subject_type="Lab", teaching_unit="AIDS"),
                AcademicPlanSubject(subject_id=202, proposal_ref="P004", subject_type="Theory", teaching_unit="AIDS"),
            ])

            # Combined Theory Monday P1 (09:00-10:00): 4 timetable rows, 2 distinct subject_ids, session_ref G0001-P1.
            db.session.add_all([
                Timetable(timetable_id=1, department_id=1, academic_year=1, semester=2, section="A", day_of_week="Monday", period_number=1, start_time=time(9), end_time=time(10), subject_id=101, staff_id=10, room_number="LH1"),
                Timetable(timetable_id=2, department_id=1, academic_year=1, semester=2, section="B", day_of_week="Monday", period_number=1, start_time=time(9), end_time=time(10), subject_id=101, staff_id=10, room_number="LH1"),
                Timetable(timetable_id=3, department_id=2, academic_year=1, semester=2, section="A", day_of_week="Monday", period_number=1, start_time=time(9), end_time=time(10), subject_id=102, staff_id=10, room_number="LH1"),
                Timetable(timetable_id=4, department_id=2, academic_year=1, semester=2, section="B", day_of_week="Monday", period_number=1, start_time=time(9), end_time=time(10), subject_id=102, staff_id=10, room_number="LH1"),
                # 2-period Lab block Monday P2-P3 (10:00-12:00) for AIDS Sec A.
                Timetable(timetable_id=5, department_id=1, academic_year=1, semester=2, section="A", day_of_week="Monday", period_number=2, start_time=time(10), end_time=time(11), subject_id=201, staff_id=11, room_number="LAB1"),
                Timetable(timetable_id=6, department_id=1, academic_year=1, semester=2, section="A", day_of_week="Monday", period_number=3, start_time=time(11), end_time=time(12), subject_id=201, staff_id=11, room_number="LAB1"),
                # Single Theory Monday P4 (13:00-14:00) for AIDS Sec A.
                Timetable(timetable_id=7, department_id=1, academic_year=1, semester=2, section="A", day_of_week="Monday", period_number=4, start_time=time(13), end_time=time(14), subject_id=202, staff_id=11, room_number="R101"),
            ])
            db.session.flush()
            db.session.add_all([
                AcademicPlanSession(timetable_id=1, group_ref="G0001", session_ref="G0001-P1"),
                AcademicPlanSession(timetable_id=2, group_ref="G0001", session_ref="G0001-P1"),
                AcademicPlanSession(timetable_id=3, group_ref="G0001", session_ref="G0001-P1"),
                AcademicPlanSession(timetable_id=4, group_ref="G0001", session_ref="G0001-P1"),
                AcademicPlanSession(timetable_id=5, group_ref="G0100", session_ref="G0100-P1"),
                AcademicPlanSession(timetable_id=6, group_ref="G0100", session_ref="G0100-P2"),
                AcademicPlanSession(timetable_id=7, group_ref="G0200", session_ref="G0200-P1"),
            ])
            db.session.commit()

    def login(self, role, uid):
        with self.client.session_transaction() as sess:
            sess.clear()
            if role:
                sess.update(user_role=role, user_id=uid)

    def _sheet_to_payload(self, sheet_json, default_status="Present", overrides=None):
        overrides = overrides or {}
        records = []
        for r in sheet_json["rows"]:
            key = (r["timetable_id"], r["student_id"])
            rec = {
                "timetable_id": r["timetable_id"],
                "student_id": r["student_id"],
                "status": overrides.get(key, default_status),
            }
            if r["row_version"] is not None or sheet_json["state"] != "Pending":
                rec["row_version"] = r["row_version"]
            records.append(rec)
        selector = (
            {"mode": "session_ref", "session_ref": sheet_json["sessions"][0]["session_ref"]}
            if sheet_json["mode"] == "session_ref"
            else {"mode": "group_ref", "group_ref": sheet_json["sessions"][0]["group_ref"]}
            if sheet_json["mode"] == "group_ref"
            else {"mode": "timetable_id", "timetable_id": sheet_json["sessions"][0]["timetable_id"]}
        )
        return {"session_date": sheet_json["session_date"], **selector, "records": records}

    def test_cross_dept_combined_theory_preserves_distinct_subject_ids(self):
        self.login("faculty", 10)
        sched = self.client.get(ROOT + "/schedule", query_string={"date": LAST_MONDAY.isoformat()})
        self.assertEqual(sched.status_code, 200)
        self.assertEqual(len(sched.json["units"]), 1)
        unit = sched.json["units"][0]
        self.assertEqual(unit["unit_type"], "combined_theory")
        self.assertEqual(len(unit["slots"]), 4)
        self.assertEqual({s["subject_id"] for s in unit["slots"]}, {101, 102})

        sheet = self.client.get(
            ROOT + "/sheet",
            query_string={"session_date": LAST_MONDAY.isoformat(), "session_ref": "G0001-P1"},
        )
        self.assertEqual(sheet.status_code, 200)
        self.assertEqual(sheet.json["state"], "Pending")
        self.assertEqual(sheet.json["total"], 8)

        payload = self._sheet_to_payload(sheet.json, overrides={(1, 1): "Absent", (3, 5): "OD"})
        save = self.client.post(ROOT + "/sheet", json=payload)
        self.assertEqual(save.status_code, 201)
        self.assertEqual(save.json["saved_count"], 8)
        self.assertEqual(len(save.json["sessions"]), 4)

        with self.app.app_context():
            sessions = AttendanceSession.query.order_by(AttendanceSession.timetable_id).all()
            self.assertEqual([(s.department_id, s.section, s.subject_id, s.is_combined, s.duration_minutes) for s in sessions], [
                (1, "A", 101, True, 60),
                (1, "B", 101, True, 60),
                (2, "A", 102, True, 60),
                (2, "B", 102, True, 60),
            ])
            self.assertEqual(len({s.save_batch_id for s in sessions}), 1)
            self.assertEqual(PeriodAttendance.query.count(), 8)
            self.assertEqual(PeriodAttendanceChange.query.filter_by(change_type="Create", previous_status=None).count(), 8)

        # Duplicate initial save must fail 409.
        self.assertEqual(self.client.post(ROOT + "/sheet", json=payload).status_code, 409)

        # Student in AIML (dept 2) sees ONLY subject_id 102 with OD separate from Present.
        self.login("student", 5)
        st_data = self.client.get(STUDENT_ROOT).json
        self.assertEqual(st_data["subjects"][0]["subject_id"], 102)
        self.assertEqual(st_data["summary"]["od_periods"], 1)
        self.assertEqual(st_data["summary"]["present_periods"], 0)
        self.assertEqual(st_data["summary"]["percentage"], 0)

    def test_multi_period_lab_atomic_save_and_single_period_correction(self):
        self.login("faculty", 11)
        sched = self.client.get(ROOT + "/schedule", query_string={"date": LAST_MONDAY.isoformat()})
        self.assertEqual(sched.status_code, 200)
        by_type = {u["unit_type"]: u for u in sched.json["units"]}
        self.assertIn("lab_block", by_type)
        self.assertEqual(by_type["lab_block"]["period_numbers"], [2, 3])
        self.assertEqual(by_type["lab_block"]["total_duration_minutes"], 120)

        sheet = self.client.get(
            ROOT + "/sheet",
            query_string={"session_date": LAST_MONDAY.isoformat(), "group_ref": "G0100"},
        )
        self.assertEqual(sheet.status_code, 200)
        self.assertEqual(sheet.json["total"], 4)  # 2 students x 2 periods
        payload = self._sheet_to_payload(sheet.json)
        self.assertEqual(self.client.post(ROOT + "/sheet", json=payload).status_code, 201)

        # Correct ONLY Period 3 (timetable_id=6) for student 1 -> Absent.
        p3_sheet = self.client.get(
            ROOT + "/sheet",
            query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 6},
        ).json
        patch_payload = self._sheet_to_payload(p3_sheet, overrides={(6, 1): "Absent"})
        patch_payload["reason"] = "Left after first lab hour"
        res = self.client.patch(ROOT + "/sheet", json=patch_payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.json["created_count"], res.json["updated_count"]), (0, 1))

        # Stale row_version must fail 409.
        stale = self.client.patch(ROOT + "/sheet", json=patch_payload)
        self.assertEqual(stale.status_code, 409)

        # Student 1 has 1 Present (60 min) + 1 Absent (60 min) = 50%.
        self.login("student", 1)
        st = self.client.get(STUDENT_ROOT).json["summary"]
        self.assertEqual((st["recorded_periods"], st["present_periods"], st["absent_periods"]), (2, 1, 1))
        self.assertEqual((st["recorded_minutes"], st["present_minutes"], st["percentage"]), (120, 60, 50.0))

        # Audit log on P3 shows 2 Creates + 1 Update with reason.
        self.login("faculty", 11)
        p3_sess_id = p3_sheet["sessions"][0]["session_id"]
        changes = self.client.get(f"{ROOT}/sessions/{p3_sess_id}/changes").json["changes"]
        self.assertEqual(len(changes), 3)
        updates = [c for c in changes if c["change_type"] == "Update"]
        self.assertEqual(len(updates), 1)
        self.assertEqual((updates[0]["previous_status"], updates[0]["new_status"], updates[0]["reason"]), ("Present", "Absent", "Left after first lab hour"))

    def test_partial_attendance_completion_and_rollback(self):
        # Seed a partial session (only student 1 saved) directly in DB.
        with self.app.app_context():
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            sess = AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=7, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=202, staff_id=11,
                period_number=4, start_time=time(13), end_time=time(14), duration_minutes=60,
                subject_type="Theory", group_ref="G0200", session_ref="G0200-P1",
                room_number="R101", is_combined=False, created_by=11, created_at=now, updated_at=now,
            )
            db.session.add(sess)
            db.session.flush()
            rec = PeriodAttendance(
                session_id=sess.session_id, student_id=1, status="Present",
                row_version=1, marked_by=11, marked_at=now,
            )
            db.session.add(rec)
            db.session.flush()
            db.session.add(PeriodAttendanceChange(
                period_attendance_id=rec.period_attendance_id, session_id=sess.session_id,
                change_type="Create", previous_status=None, new_status="Present",
                changed_by=11, changed_at=now,
            ))
            db.session.commit()

        self.login("faculty", 11)
        sheet = self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 7}).json
        self.assertEqual(sheet["state"], "Partially uploaded")
        patch_payload = self._sheet_to_payload(sheet, overrides={(7, 2): "OD"})
        res = self.client.patch(ROOT + "/sheet", json=patch_payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.json["created_count"], res.json["updated_count"]), (1, 0))

        # Rollback verification on injected commit failure during Lab block save.
        lab_sheet = self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "group_ref": "G0100"}).json
        lab_payload = self._sheet_to_payload(lab_sheet)
        with patch.object(db.session, "commit", side_effect=RuntimeError("boom")), \
                self.assertLogs(self.app.logger, "ERROR"):
            self.assertEqual(self.client.post(ROOT + "/sheet", json=lab_payload).status_code, 500)
        with self.app.app_context():
            self.assertEqual(AttendanceSession.query.filter_by(group_ref="G0100").count(), 0)
            self.assertEqual(PeriodAttendance.query.count(), 2)  # Only the earlier P4 session rows.

    def test_immutable_snapshots_after_timetable_and_subject_mutation(self):
        self.login("faculty", 11)
        sheet = self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 7}).json
        self.assertEqual(self.client.post(ROOT + "/sheet", json=self._sheet_to_payload(sheet)).status_code, 201)

        with self.app.app_context():
            slot = db.session.get(Timetable, 7)
            slot.start_time = time(14)
            slot.end_time = time(15, 30)
            slot.room_number = "NEW-999"
            db.session.get(AcademicPlanSubject, 202).subject_type = "Lab"
            db.session.commit()

        hist = self.client.get(ROOT + "/history", query_string={
            "department_id": 1, "academic_year": 1, "section": "A", "batch": "2026-2030", "subject_id": 202
        })
        self.assertEqual(hist.status_code, 200)
        s = hist.json["sessions"][0]
        self.assertEqual((s["start_time"], s["end_time"], s["duration_minutes"], s["subject_type"], s["room_number"]),
                         ("13:00", "14:00", 60, "Theory", "R101"))

    def test_authorization_weekday_future_and_ambiguous_batch(self):
        # Unauthenticated / student blocked.
        self.login(None, None)
        self.assertEqual(self.client.get(ROOT + "/schedule", query_string={"date": LAST_MONDAY.isoformat()}).status_code, 403)
        self.login("student", 1)
        self.assertEqual(self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 7}).status_code, 403)

        # Wrong faculty blocked.
        self.login("faculty", 10)
        self.assertEqual(self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 7}).status_code, 403)
        self.assertEqual(self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "group_ref": "G0100"}).status_code, 403)

        # Wrong weekday & future date rejected.
        self.login("faculty", 11)
        self.assertEqual(self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_TUESDAY.isoformat(), "timetable_id": 7}).status_code, 400)
        self.assertEqual(self.client.get(ROOT + "/sheet", query_string={"session_date": NEXT_MONDAY.isoformat(), "timetable_id": 7}).status_code, 400)

        # Ambiguous batch rejected with 409.
        with self.app.app_context():
            db.session.add(ClassAdvisor(staff_id=11, department_id=1, academic_year=1, section="A", batch="2025-2029"))
            db.session.commit()
        self.assertEqual(self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 7}).status_code, 409)

    def test_legacy_coexistence_and_db_audit_integrity_constraints(self):
        # Record BOTH legacy overall + legacy daily subject attendance in `attendance`.
        with self.app.app_context():
            db.session.add_all([
                Attendance(student_id=1, subject_id=None, attendance_date=LAST_MONDAY, status="Present", marked_by=12),
                Attendance(student_id=1, subject_id=202, attendance_date=LAST_MONDAY, status="Absent", marked_by=11),
            ])
            db.session.commit()

        self.login("faculty", 11)
        sheet = self.client.get(ROOT + "/sheet", query_string={"session_date": LAST_MONDAY.isoformat(), "timetable_id": 7}).json
        self.assertEqual(self.client.post(ROOT + "/sheet", json=self._sheet_to_payload(sheet)).status_code, 201)

        self.login("student", 1)
        legacy = self.client.get("/api/attendance").json
        period = self.client.get(STUDENT_ROOT).json
        # Legacy overall untouched (1/1 Present); legacy daily subject separate (0/1 Absent).
        self.assertEqual(legacy["overall"], {"present": 1, "total": 1, "percentage": 100.0})
        self.assertEqual(legacy["subjects"][0]["total"], 1)
        self.assertEqual(legacy["subjects"][0]["present"], 0)
        # Period-wise summary counts ONLY the 60-min Present period (never mixes legacy Absent!).
        self.assertEqual(period["summary"]["recorded_periods"], 1)
        self.assertEqual(period["summary"]["present_periods"], 1)
        self.assertEqual(period["summary"]["recorded_minutes"], 60)
        self.assertEqual(period["summary"]["percentage"], 100.0)

        # DB-level CHECK and composite FK enforcement.
        with self.app.app_context():
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            other_sess = AttendanceSession(
                session_date=LAST_MONDAY, timetable_id=5, department_id=1, academic_year=1,
                semester=2, section="A", batch="2026-2030", subject_id=201, staff_id=11,
                period_number=2, start_time=time(10), end_time=time(11), duration_minutes=60,
                subject_type="Lab", created_by=11, created_at=now, updated_at=now,
            )
            db.session.add(other_sess)
            db.session.flush()
            pa = PeriodAttendance.query.filter_by(student_id=1).first()
            # Mismatched session_id on audit row must fail composite FK!
            db.session.add(PeriodAttendanceChange(
                period_attendance_id=pa.period_attendance_id,
                session_id=other_sess.session_id,
                change_type="Update",
                previous_status="Present",
                new_status="Absent",
                changed_by=11,
                changed_at=now,
            ))
            with self.assertRaises(IntegrityError):
                db.session.flush()
            db.session.rollback()

            # Invalid change_type/previous_status combination must fail CHECK constraint!
            db.session.add(PeriodAttendanceChange(
                period_attendance_id=pa.period_attendance_id,
                session_id=pa.session_id,
                change_type="Update",
                previous_status=None,
                new_status="Absent",
                changed_by=11,
                changed_at=now,
            ))
            with self.assertRaises(IntegrityError):
                db.session.flush()
            db.session.rollback()

            # Legacy attendance rows remained untouched.
            self.assertEqual(Attendance.query.count(), 2)

    def test_period_exports_preserve_two_periods_and_authorization(self):
        from io import BytesIO
        from openpyxl import load_workbook
        self.login("faculty", 11)
        schedule = self.client.get(ROOT + "/schedule", query_string={"date": LAST_MONDAY.isoformat()}).json
        lab = next(u for u in schedule["units"] if u["unit_type"] == "lab_block")
        sheet = self.client.get(ROOT + "/sheet", query_string={
            "session_date": LAST_MONDAY.isoformat(), **lab["selection_key"]
        }).json
        self.assertEqual(self.client.post(ROOT + "/sheet", json=self._sheet_to_payload(
            sheet, overrides={(6, 1): "OD"})).status_code, 201)
        query = dict(department_id=1, academic_year=1, section="A", batch="2026-2030", subject_id=201)
        response = self.client.get(ROOT + "/history/export", query_string=query)
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.data))
        self.assertEqual(workbook["Period Records"].max_row, 5)
        self.assertEqual(workbook["Correction history"].max_row, 5)
        monthly = workbook[LAST_MONDAY.isoformat()[:7]]
        self.assertEqual(monthly.max_column, 4)
        self.assertIn("P2", monthly.cell(1, 3).value)
        self.assertIn("P3", monthly.cell(1, 4).value)
        self.assertTrue(workbook["Summary"]["E3"].value.startswith("=SUMIFS("))
        view = self.client.get(ROOT + "/history/view", query_string=query)
        self.assertEqual(view.status_code, 200)
        self.assertIn(b"Period Records", view.data)
        self.login("faculty", 10)
        self.assertEqual(self.client.get(ROOT + "/history/export", query_string=query).status_code, 403)
        self.login("student", 1)
        self.assertEqual(self.client.get(ROOT + "/history/view", query_string=query).status_code, 403)

    def test_period_export_search_and_google_selection(self):
        from io import BytesIO
        from openpyxl import load_workbook
        from unittest.mock import patch
        import os
        self.login("faculty", 11)
        sheet = self.client.get(ROOT + "/sheet", query_string={
            "session_date": LAST_MONDAY.isoformat(), "timetable_id": 7
        }).json
        self.assertEqual(self.client.post(ROOT + "/sheet", json=self._sheet_to_payload(sheet)).status_code, 201)
        query = dict(department_id=1, academic_year=1, section="A", batch="2026-2030",
                     subject_id=202, search="Student1")
        response = self.client.get(ROOT + "/history/export", query_string=query)
        workbook = load_workbook(BytesIO(response.data))
        self.assertEqual(workbook["Period Records"].max_row, 2)
        self.assertEqual(workbook["Correction history"].max_row, 2)
        with patch.dict(os.environ, GOOGLE_CLIENT_ID="fake", GOOGLE_CLIENT_SECRET="fake",
                        GOOGLE_REDIRECT_URI="http://localhost/api/faculty/attendance/manage/google/callback"):
            response = self.client.get(ROOT + "/history/google", query_string=query)
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as sess:
            pending = sess["attendance_google_pending"]
            self.assertEqual(pending["kind"], "period_history")
            self.assertEqual(pending["selection"]["search"], "Student1")

    def test_rollout_disables_only_legacy_subject_writes(self):
        self.login("faculty", 11)
        self.app.config["PERIOD_ATTENDANCE_ENABLED"] = True
        try:
            self.assertEqual(self.client.post("/api/faculty/attendance/subject", json={"subject_id": 201}).status_code, 409)
            self.assertEqual(self.client.post("/api/faculty/attendance/manage/sheet", json={"subject_id": 201}).status_code, 409)
            self.login("faculty", 12)
            query = dict(department_id=1, academic_year=1, section="A", batch="2026-2030",
                         attendance_date=LAST_MONDAY.isoformat())
            sheet = self.client.get("/api/faculty/attendance/manage/sheet", query_string=query)
            self.assertEqual(sheet.status_code, 200)
            records = [{"student_id": r["student_id"], "status": "Present", "version": r["version"]}
                       for r in sheet.json["rows"]]
            self.assertEqual(self.client.post("/api/faculty/attendance/manage/sheet", json={**query, "records": records}).status_code, 201)
        finally:
            self.app.config["PERIOD_ATTENDANCE_ENABLED"] = False

    def test_period_preview_formats_percentages_and_preserves_excel_formulas(self):
        from io import BytesIO
        from openpyxl import load_workbook
        self.login("faculty", 11)
        sheet = self.client.get(ROOT + "/sheet", query_string={
            "session_date": LAST_MONDAY.isoformat(), "group_ref": "G0100"
        }).json
        payload = self._sheet_to_payload(sheet, overrides={(6, 1): "Absent"})
        self.assertEqual(self.client.post(ROOT + "/sheet", json=payload).status_code, 201)
        query = dict(department_id=1, academic_year=1, section="A", batch="2026-2030", subject_id=201)
        preview = self.client.get(ROOT + "/history/view", query_string=query)
        self.assertEqual(preview.status_code, 200)
        self.assertIn(b"<td>50.00%</td>", preview.data)
        self.assertIn(b"<td>100.00%</td>", preview.data)
        self.assertNotIn(b"Student ID", preview.data)
        response = self.client.get(ROOT + "/history/export", query_string=query)
        workbook = load_workbook(BytesIO(response.data))
        self.assertEqual(workbook["Summary"]["H3"].number_format, "0.00%")
        self.assertEqual(workbook["Summary"]["H3"].data_type, "f")
        self.assertTrue(workbook["Summary"].column_dimensions["I"].hidden)
        self.assertTrue(workbook["Period Records"].column_dimensions["M"].hidden)
