"""Run with python -m unittest discover -s tests. Only in-memory SQLite is used."""
import unittest
from datetime import time
from pathlib import Path
from unittest.mock import patch

from extensions import db
from models import (
    Attendance, ClassAdvisor, Department, Staff, Student, StudentVoice, Subject, Timetable
)
from test_student_documents import isolated_app

ATTENDANCE = "/api/faculty/attendance"
VOICE = "/api/faculty/student-voice"


class ClassAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = isolated_app()

    def setUp(self):
        self.client = self.app.test_client()
        with self.app.app_context():
            self.assertEqual(str(db.engine.url), "sqlite:///:memory:")
            self.addCleanup(db.engine.dispose)
            db.session.execute(db.text("PRAGMA foreign_keys=ON"))
            for model in (Department, Staff, Student, Subject, Timetable, ClassAdvisor,
                          Attendance, StudentVoice):
                model.__table__.create(db.session.connection())

            for n in (1, 2):
                db.session.add(Department(department_id=n, department_name=f"Dept {n}",
                                          department_code=f"D{n}"))
            db.session.flush()
            for n in (10, 11, 12):
                db.session.add(Staff(staff_id=n, staff_name=f"Teacher {n}",
                                     department_id=1, password_hash="!"))
            db.session.flush()
            db.session.add(ClassAdvisor(staff_id=10, department_id=1, academic_year=2,
                                        section="A", batch="2025"))
            # Only student 1 matches all four advisor dimensions.
            for n in range(1, 7):
                db.session.add(Student(
                    student_id=n, register_no=f"S{n}", first_name=f"Student {n}",
                    password_hash="!", department_id=2 if n == 3 else 1,
                    year=3 if n == 4 else 2, section="B" if n == 5 else "A",
                    semester=3, batch=None if n == 6 else "2024" if n == 2 else "2025"
                ))
            for n in (1, 2, 3):
                db.session.add(Subject(subject_id=n, subject_name=f"Course {n}",
                                       subject_code=f"C{n}", department_id=1, semester=3,
                                       staff_id=11 if n == 3 else 10))
            db.session.flush()
            db.session.add(Timetable(
                staff_id=11, subject_id=3, department_id=1, academic_year=2, semester=3,
                section="A", day_of_week="Monday", period_number=1,
                start_time=time(9), end_time=time(10)
            ))
            db.session.commit()
        self.login("faculty", 10)

    def login(self, role, user_id):
        with self.client.session_transaction() as session:
            session.clear()
            session.update(user_role=role, user_id=user_id)

    def roster(self, **params):
        return self.client.get(ATTENDANCE + "/students", query_string=params)

    def save(self, ids=(1,), subject=None, status="Present", **extra):
        records = [{"student_id": i, "status": status} for i in ids]
        payload = dict(attendance_date="2026-01-15", records=records)
        mode = "overall"
        if subject is not None:
            mode = "subject"
            payload["subject_id"] = subject
        payload.update(extra)
        return self.client.post(f"{ATTENDANCE}/{mode}", json=payload)

    def test_model_and_schema(self):
        self.assertTrue(Attendance(subject_id=None).is_overall)
        self.assertFalse(Attendance(subject_id=1).is_overall)
        self.assertTrue(Attendance.subject_id.nullable)
        sql = (Path(__file__).resolve().parents[1] / "edusphere_schema.sql").read_text()
        ddl = sql.split("CREATE TABLE `attendance` (")[1].split(";")[0]
        self.assertIn("`subject_id` INTEGER,", ddl)
        self.assertNotIn("attendance_type", ddl)
        self.assertNotIn("attendance_type", Attendance.__table__.columns)

    def test_overall_and_subject_rosters(self):
        classes = self.client.get(ATTENDANCE + "/classes").json
        self.assertEqual([c["batch"] for c in classes], ["2025"])
        for params in ({}, {"subject_id": 1}):
            self.assertEqual([s["student_id"] for s in self.roster(**params).json], [1])
            self.assertEqual(self.roster(batch="2024", **params).status_code, 403)

    def test_no_cross_class_or_batch_writes(self):
        for subject in (None, 1):
            for n in range(2, 7):
                self.assertEqual(self.save((1, n), subject).status_code, 403)
            self.assertEqual(self.save(subject=subject, batch="2024").status_code, 403)
        with self.app.app_context():
            self.assertEqual(Attendance.query.count(), 0)

    def test_save_scopes_duplicate_and_student_summary(self):
        for subject, status in ((None, "Present"), (1, "Absent"), (2, "OD")):
            self.assertEqual(self.save(subject=subject, status=status).status_code, 201)
            self.assertEqual(self.save(subject=subject).status_code, 409)
        with self.app.app_context():
            self.assertEqual({(a.subject_id, a.status, a.marked_by) for a in Attendance.query},
                             {(None, "Present", 10), (1, "Absent", 10), (2, "OD", 10)})
        self.login("student", 1)
        data = self.client.get("/api/attendance").json
        self.assertEqual(data["overall"], dict(total=1, present=1, percentage=100))
        self.assertEqual(len(data["subjects"]), 2)
        self.assertEqual(len(data["records"]), 3)
        self.login("student", 2)
        self.assertEqual(self.client.get("/api/attendance?student_id=1").json["records"], [])

    def test_subject_instructor_and_ambiguous_batch(self):
        self.assertEqual(self.roster(subject_id=3).status_code, 403)
        self.assertEqual(self.save(subject=3).status_code, 403)
        self.login("faculty", 11)
        self.assertEqual(self.roster().status_code, 403)
        self.assertEqual(self.save().status_code, 403)
        self.assertEqual([s["student_id"] for s in self.roster(subject_id=3).json], [1])
        self.assertEqual(self.save((2,), subject=3).status_code, 403)
        self.assertEqual(self.save(subject=3).status_code, 201)
        with self.app.app_context():
            db.session.add(ClassAdvisor(staff_id=12, department_id=1, academic_year=2,
                                        section="A", batch="2024"))
            db.session.commit()
        self.assertEqual(self.roster(subject_id=3, batch="2024").status_code, 403)
        self.assertEqual(self.save((2,), subject=3, batch="2024").status_code, 403)

    def test_timetable_and_assigned_batch_must_both_match(self):
        with self.app.app_context():
            db.session.add(Timetable(
                staff_id=10, subject_id=1, department_id=1, academic_year=2, semester=3,
                section="A", day_of_week="Tuesday", period_number=1,
                start_time=time(9), end_time=time(10)
            ))
            db.session.add(ClassAdvisor(staff_id=12, department_id=1, academic_year=2,
                                        section="A", batch="2024"))
            db.session.commit()
        self.assertEqual([s["student_id"] for s in self.roster(subject_id=1).json], [1])
        self.assertEqual(self.roster(subject_id=1, batch="2024").status_code, 403)
        self.assertEqual(self.save((2,), subject=1).status_code, 403)
        self.assertEqual(self.save(subject=1).status_code, 201)
        self.login("faculty", 12)
        self.assertEqual([s["student_id"] for s in self.roster().json], [2])
        self.assertEqual(self.save((2,), subject=1).status_code, 403)

    def test_semester_and_role_checks(self):
        with self.app.app_context():
            db.session.get(Student, 1).semester = 4
            db.session.commit()
        self.assertEqual(self.roster(subject_id=1).json, [])
        self.assertEqual(self.save(subject=1).status_code, 403)
        for role in ("admin", "faculty"):
            self.login(role, 1)
            self.assertEqual(self.client.get("/api/attendance").status_code, 403)
        self.login("student", 10)
        self.assertEqual(self.roster().status_code, 403)
        self.assertEqual(self.save().status_code, 403)
        self.assertEqual(self.save(subject=1).status_code, 403)

    def test_invalid_requests(self):
        self.assertEqual(self.roster(subject_id="invalid").status_code, 400)
        self.assertEqual(self.save((1, 1)).status_code, 400)
        self.assertEqual(self.save(status=[]).status_code, 400)
        self.assertEqual(self.save(subject_id=1).status_code, 400)
        self.assertEqual(self.save(subject=True).status_code, 400)
        self.assertEqual(self.save(attendance_date="invalid").status_code, 400)

    def test_failed_commit(self):
        with patch.object(db.session, "commit", side_effect=RuntimeError), \
                self.assertLogs(self.app.logger, "ERROR"):
            self.assertEqual(self.save(subject=1).status_code, 500)
        with self.app.app_context():
            self.assertEqual(Attendance.query.count(), 0)

    def submit_voice(self, uid, audience="Class Advisor", anonymous=False):
        self.login("student", uid)
        response = self.client.post("/api/student-voice", json=dict(
            title="Question", description="Synthetic feedback", category="Academic",
            voice_type="Feedback", target_audience=audience, is_anonymous=anonymous
        ))
        self.assertEqual(response.status_code, 201)
        self.login("faculty", 10)
        return response.json["voice_id"]

    def resolve(self, voice_id):
        return self.client.put(f"{VOICE}/{voice_id}/status", json={"status": "Resolved"})

    def test_advisor_listing_and_update(self):
        own = self.submit_voice(1)
        self.submit_voice(2)
        self.assertEqual([v["voice_id"] for v in self.client.get(VOICE).json], [own])
        self.assertEqual(self.resolve(own).status_code, 200)
        self.assertEqual(self.client.get(VOICE).json[0]["status"], "Resolved")

    def test_outside_class_voice_hidden_and_unchanged(self):
        for uid in range(2, 7):
            with self.subTest(student=uid):
                voice = self.submit_voice(uid)
                self.assertEqual(self.client.get(VOICE).json, [])
                self.assertEqual(self.resolve(voice).status_code, 403)
                with self.app.app_context():
                    entry = db.session.get(StudentVoice, voice)
                    self.assertEqual(entry.status, "Pending")
                    self.assertIsNone(entry.resolved_at)

    def test_anonymous_and_audience_boundaries(self):
        private = self.submit_voice(1, anonymous=True)
        entry = self.client.get(VOICE).json[0]
        self.assertEqual(entry["student_name"], "Anonymous Student")
        self.assertIsNone(entry["register_no"])
        self.assertNotIn("student_id", entry)
        general = self.submit_voice(2, "Faculty", True)
        other = self.submit_voice(3, "Faculty")
        admin = self.submit_voice(1, "Administration")
        self.login("faculty", 11)
        self.assertEqual([v["voice_id"] for v in self.client.get(VOICE).json], [general])
        for hidden in (private, other, admin):
            self.assertEqual(self.resolve(hidden).status_code, 403)
        self.assertEqual(self.resolve(general).status_code, 200)

    def test_incomplete_assignment_denied(self):
        voice = self.submit_voice(1)
        with self.app.app_context():
            ClassAdvisor.query.one().batch = None
            db.session.commit()
        self.assertEqual(self.client.get(VOICE).json, [])
        self.assertEqual(self.resolve(voice).status_code, 403)
        self.assertEqual(self.roster().status_code, 403)
        self.assertEqual(self.save().status_code, 403)
